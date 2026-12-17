// Sign a local Synapse (set up by live_env setup) in to its environment's OIS and save the session for agents.
//
// usage: node sign_in.mjs --synapse <dir> --state <state.json> --playwright-dir <dir>
//                         [--timeout-min 15] [--headless] [--probe <png>]
//
// Default: opens a visible Chromium on the desktop (DISPLAY on a Cursor VM) at https://localhost:<port>/chat and waits
// for a person to sign in. With LIVE_ENV_USERNAME_<KEY> and LIVE_ENV_PASSWORD_<KEY> set, it signs in that native OIS
// test account itself (a federated account leaves OIS for its identity provider and stops). Either way it saves
// <state dir>/storage-state.json without the synapse-application cookie: a leftover one from another application
// overrides SYNAPSE_DEV_APPLICATION and empties the agent catalog.
// --probe <png>: only open Synapse, wait for the OIS sign-in page, screenshot it and exit (no sign-in, no session).
// Never prints a cookie, token or password.
import { chmodSync, existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';

const args = Object.fromEntries(
  process.argv.slice(2).reduce((pairs, arg, i, all) => {
    if (!arg.startsWith('--')) return pairs;
    const next = all[i + 1];
    pairs.push([arg.slice(2), next && !next.startsWith('--') ? next : true]); // pragma: allowlist secret
    return pairs;
  }, []),
);
const report = (level, what, detail) => console.log(`${level.padEnd(4)}  ${what.padEnd(20)} ${detail}`);
const fail = (what, detail) => {
  report('FAIL', what, detail);
  process.exit(1);
};

if (!args.state || !existsSync(args.state)) fail('setup', 'run live_env setup first (no state file)');
if (!args['playwright-dir']) fail('playwright', 'no --playwright-dir (run through live_env sign-in)');
const state = JSON.parse(readFileSync(args.state, 'utf8'));
const stateDir = path.dirname(args.state);
const base = `https://localhost:${state.port}`;
const envVar = (prefix) => `${prefix}_${state.env.toUpperCase().replace(/[^A-Z0-9]/g, '_')}`;
const username = process.env[envVar('LIVE_ENV_USERNAME')];
const password = process.env[envVar('LIVE_ENV_PASSWORD')];
const siteHost = new URL(state.siteOrigin).host;
const timeoutMs = Number(args['timeout-min'] ?? 15) * 60_000;

const req = createRequire(path.join(path.resolve(args['playwright-dir']), 'package.json'));
const { chromium } = req('@playwright/test');

const headless = Boolean(args.headless) || (!process.env.DISPLAY && process.platform === 'linux');
const context = await chromium.launchPersistentContext(path.join(stateDir, 'chromium-profile'), {
  headless,
  ignoreHTTPSErrors: true, // pragma: allowlist secret
  viewport: { width: 1440, height: 900 },
});
const dropAppCookie = () => context.clearCookies({ name: 'synapse-application' });
const sessionCookie = async () => (await context.cookies(base)).some((c) => /next-auth\.session-token/.test(c.name));
const onSynapse = (url) => url.startsWith(base) && !/\/login|\/api\/auth\//.test(new URL(url).pathname);

try {
  await dropAppCookie();
  const page = context.pages()[0] ?? (await context.newPage());
  await page.goto(`${base}/chat`, { waitUntil: 'domcontentloaded', timeout: 180_000 });

  if (args.probe) {
    await page.waitForURL((url) => url.host === siteHost, { timeout: 120_000 });
    await page.waitForLoadState('networkidle', { timeout: 60_000 }).catch(() => {});
    await page.screenshot({ path: args.probe });
    report('OK', 'sign-in page', `${new URL(page.url()).origin}${new URL(page.url()).pathname} (screenshot ${args.probe})`);
    process.exit(0);
  }

  if (await sessionCookie()) {
    report('OK', 'session', 'already signed in (saved browser profile)');
  } else if (username && password) {
    await page.waitForSelector('#AccountName', { timeout: 120_000 });
    await page.fill('#AccountName', username);
    await page.click('[data-automation-id="next-btn"]');
    const passwordField = page.locator('input[type="password"]');
    await Promise.race([
      passwordField.waitFor({ timeout: 60_000 }),
      page.waitForURL((url) => url.host !== siteHost && !url.href.startsWith(base), { timeout: 60_000 }),
    ]);
    if (new URL(page.url()).host !== siteHost) {
      fail('test account', `${envVar('LIVE_ENV_USERNAME')} is federated (OIS sent it to ${new URL(page.url()).host}); use a native OIS account or the desktop sign-in`);
    }
    await passwordField.fill(password);
    await passwordField.press('Enter');
    report('OK', 'test account', `submitted ${envVar('LIVE_ENV_USERNAME')} (password not shown)`);
  } else {
    report('WAIT', 'sign-in', `${headless ? 'no display: rerun with a desktop, or set ' + envVar('LIVE_ENV_USERNAME') + ' / ' + envVar('LIVE_ENV_PASSWORD') : 'a person signs in now in the Chromium window on the desktop'} (${base}/chat, waiting up to ${timeoutMs / 60_000} min)`);
  }

  const deadline = Date.now() + timeoutMs;
  while (!((await sessionCookie()) && onSynapse(page.url()))) {
    if (Date.now() > deadline) fail('sign-in', `no Synapse session after ${timeoutMs / 60_000} min (page: ${new URL(page.url()).origin}${new URL(page.url()).pathname})`);
    await page.waitForTimeout(2_000);
  }
  const session = await context.request.get(`${base}/api/auth/session`);
  const body = session.ok() ? await session.json().catch(() => ({})) : {};
  if (!body?.user) fail('session', `/api/auth/session answered ${session.status()} without a user`);
  await dropAppCookie();
  const out = path.join(stateDir, 'storage-state.json');
  await context.storageState({ path: out });
  chmodSync(out, 0o600);
  report('OK', 'session', `signed in; saved ${out} without the synapse-application cookie (agents load it as storageState)`);
} finally {
  await context.close();
}
