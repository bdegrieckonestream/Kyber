// Read the application's AppUniqueID from the platform after sign-in, and write it into the live_env mapping.
//
// usage: node discover_app.mjs --synapse <dir> --state <state.json>
//
// Synapse resolves AppUniqueID itself (Authentication/Logon, then Application/OpenApplication, then the SessionInfo
// bytes), but locally it calls the origin of NEXTAUTH_URL, localhost, and setting ONESTREAM_CLOUD_SITE_ORIGIN in its
// server breaks the OAuth callback guard. This runs that same Synapse code (through jiti, from the checkout) in its own
// process with ONESTREAM_CLOUD_SITE_ORIGIN set to the environment's site, using the OIS access token in the saved
// session (decrypted with .env.local's AUTH_SECRET). Prints application names and the AppUniqueID, never a token.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const args = Object.fromEntries(
  process.argv.slice(2).reduce((pairs, arg, i, all) => {
    if (arg.startsWith('--')) pairs.push([arg.slice(2), all[i + 1]]);
    return pairs;
  }, []),
);
const report = (level, what, detail) => console.log(`${level.padEnd(4)}  ${what.padEnd(20)} ${detail}`);
const fail = (what, detail) => {
  report('FAIL', what, detail);
  process.exit(1);
};

if (!args.state || !existsSync(args.state)) fail('setup', 'run live_env setup first (no state file)');
const synapse = path.resolve(args.synapse);
const statePath = args.state;
const state = JSON.parse(readFileSync(statePath, 'utf8'));
const storagePath = path.join(path.dirname(statePath), 'storage-state.json');
if (!existsSync(storagePath)) fail('session', 'no saved session: run live_env sign-in first');
const envLocalPath = path.join(path.dirname(path.dirname(path.resolve(statePath))), '.env.local');
if (!existsSync(envLocalPath)) fail('.env.local', `no ${envLocalPath}: run live_env setup again`);
const envLocal = readFileSync(envLocalPath, 'utf8');
const secret = /^AUTH_SECRET=(.+)$/m.exec(envLocal)?.[1]?.trim();
if (!secret) fail('.env.local', 'no AUTH_SECRET: run live_env setup again');

const base = `https://localhost:${state.port}`;
const cookies = JSON.parse(readFileSync(storagePath, 'utf8')).cookies.filter((c) => c.domain === 'localhost');
const chunks = cookies
  .filter((c) => /next-auth\.session-token(\.\d+)?$/.test(c.name))
  .sort((a, b) => Number(a.name.split('.').pop()) - Number(b.name.split('.').pop()));
if (!chunks.length) fail('session', `the saved session has no next-auth session cookie for ${base}: run live_env sign-in again`);

const req = createRequire(path.join(synapse, 'package.json'));
let createJiti;
try {
  ({ createJiti } = req('jiti'));
} catch {
  fail('synapse checkout', `no jiti under ${synapse}/node_modules: run npm ci in the checkout`);
}
const stub = path.join(path.dirname(fileURLToPath(import.meta.url)), 'server-only-stub.mjs');
const jiti = createJiti(path.join(synapse, 'package.json'), { alias: { '@': path.join(synapse, 'src'), 'server-only': stub } });
const { decode } = await jiti.import('next-auth/jwt');
const token = await decode({ token: chunks.map((c) => c.value).join(''), secret }).catch(() => null);
if (!token?.accessToken) fail('session', 'the saved session could not be read with this AUTH_SECRET, or holds no OIS access token: run live_env sign-in again');
if (token.accessTokenExpiry && token.accessTokenExpiry < Date.now()) fail('session', 'the OIS access token in the saved session has expired: run live_env sign-in again');

process.env.ONESTREAM_CLOUD_SITE_ORIGIN = state.siteOrigin;
const { platformLogon, openApplicationWithPlatformToken } = await jiti.import(path.join(synapse, 'src/lib/onestream/platform-session.ts'));
const { parseAppUniqueIdFromSessionInfoXfBytes } = await jiti.import(path.join(synapse, 'src/lib/onestream/parse-session-info-xfbytes.ts'));

let logon;
try {
  logon = await platformLogon(token.accessToken);
} catch (error) {
  fail('platform logon', `${state.siteOrigin}: ${error.message}. If the OIS token is not accepted here, ask Ben for the appUniqueId (the deployed Synapse's mapping, or the Framework Scope table)`);
}
report('OK', 'applications', `${logon.applicationNames.length} authorized: ${logon.applicationNames.join(', ') || 'none'}`);
let application = state.application;
if (!logon.applicationNames.includes(application)) {
  if (logon.applicationNames.length !== 1) fail('application', `${application} is not among this user's applications; set application for ${state.env} in live-environments.json to one of them and run setup again`);
  report('WARN', 'application', `${application} is not authorized for this user; using the only one, ${logon.applicationNames[0]}`);
  application = logon.applicationNames[0];
}
let appUniqueId;
try {
  const xfBytes = await openApplicationWithPlatformToken(token.accessToken, logon.logonSessionInfoXfBytes, application);
  appUniqueId = parseAppUniqueIdFromSessionInfoXfBytes(xfBytes, application);
} catch (error) {
  fail('open application', `${application}: ${error.message}`);
}

const mapping = JSON.parse(readFileSync(state.mappingPath, 'utf8'));
if (application !== state.application) delete mapping.mappings[state.application];
mapping.mappings[application] = { ...mapping.mappings[application], backendUrl: state.backendUrl, appUniqueId };
mapping.updatedAt = new Date().toISOString();
writeFileSync(state.mappingPath, `${JSON.stringify(mapping, null, 2)}\n`);
if (application !== state.application) {
  writeFileSync(envLocalPath, envLocal.replace(/^SYNAPSE_DEV_APPLICATION=.*$/m, `SYNAPSE_DEV_APPLICATION=${application}`));
  writeFileSync(statePath, `${JSON.stringify({ ...state, application }, null, 2)}\n`);
}
report('OK', 'appUniqueId', `${application}: ${appUniqueId} (written to ${state.mappingPath}; not a secret, so it can go in live-environments.json)`);
report('OK', 'next', 'restart Synapse (live_env start) so it reads the new mapping and application');
console.log(`APP_UNIQUE_ID=${appUniqueId}`);
console.log(`APPLICATION=${application}`);
