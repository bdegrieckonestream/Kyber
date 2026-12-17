/**
 * The only `test` an os-test-ui spec may import. It adds, to every test:
 * - guards: fail the test on a console error, an uncaught page error, or a 5xx from `/api/xperiflow/*`
 *   (allowlist: `<RUN_DIR>/guard-allowlist.json`, an array of regex strings matched against the console text, the
 *   error message, or `<status> <METHOD> <path>` for a 5xx; the report prints it, so allow only a real error state a claim is about);
 * - a request log of every `/api/xperiflow/*` call, written to `<RUN_DIR>/requests/` for the request diff;
 * - `shot()`, which waits for open menus and animations to settle, then saves evidence screenshots for the first repeat only;
 * - a per-claim clip (the config records video for every test): `evidence/clips/c<N>-<slug>-<project>.webm`, which
 *   ends on a final hold of `OS_TEST_UI_FINAL_HOLD` ms (default 4000) so the viewer sees the result before it stops.
 */
import fs from 'node:fs';
import path from 'node:path';

import { type Locator, type Page, type TestInfo, test as base, expect } from '@playwright/test';

const runDir = process.env.RUN_DIR ?? '';
const PROXY = '/api/xperiflow/';

type RequestRecord = { method: string; path: string; signature: string; status: number | 'failed' };

function readAllowlist(): RegExp[] {
  const file = path.join(runDir, 'guard-allowlist.json');
  if (!fs.existsSync(file)) {
    return [];
  }
  const patterns: unknown = JSON.parse(fs.readFileSync(file, 'utf8'));
  return Array.isArray(patterns) ? patterns.map((pattern) => new RegExp(String(pattern))) : [];
}

function claimId(title: string): string {
  return title.split(':')[0].trim();
}

function signatureOf(pathname: string): string {
  return pathname.replace(/\/\d+(?=\/|$)/g, '/{id}');
}

/** `C2: one line per version` -> `c2-one-line-per-version-pr.webm`. The file name is the player title in a PR comment. */
function clipName(title: string, project: string): string {
  const [id, ...rest] = title.split(':');
  const slug = rest.join(':').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40).replace(/-$/, '');
  return `${id.trim().toLowerCase()}${slug === '' ? '' : `-${slug}`}-${project}.webm`;
}

/** Presentation only, like `support/walk.ts`: the last frame stays up so a clip does not end the instant the result appears. */
const FINAL_HOLD = Number(process.env.OS_TEST_UI_FINAL_HOLD ?? 4000);

/**
 * Saves the test's video as `<RUN_DIR>/evidence/clips/c<N>-<slug>-<project>.webm` on the first repeat of counted
 * labels (a dry run writes none). Playwright records VP8 at the viewport size set in `playwright.config.ts`
 * (1440x900). The final hold runs first, then the page is closed so the recording is complete; call this after the
 * request log is written.
 */
async function saveClip(page: Page, testInfo: TestInfo): Promise<void> {
  const video = page.video();
  if (video === null || testInfo.repeatEachIndex !== 0 || process.env.OS_TEST_UI_LABEL === 'dryrun') {
    return;
  }
  const file = path.join(runDir, 'evidence', 'clips', clipName(testInfo.title, testInfo.project.name));
  fs.mkdirSync(path.dirname(file), { recursive: true }); // pragma: allowlist secret
  if (!page.isClosed()) {
    await page.waitForTimeout(FINAL_HOLD);
  }
  await page.close();
  await video.saveAs(file);
}

export const test = base.extend<{ guards: void }>({
  guards: [
    async ({ page }, use, testInfo) => {
      const allow = readAllowlist();
      const problems: string[] = [];
      const requests: RequestRecord[] = [];
      const isAllowed = (text: string): boolean => allow.some((pattern) => pattern.test(text));

      page.on('console', (message) => {
        // The browser logs every 4xx/5xx response as a console error. Responses are judged below and in the
        // request log instead, so an expected 4xx (an error-state claim) does not trip the guard.
        const isNetworkEcho = message.text().startsWith('Failed to load resource: the server responded with a status of');
        if (message.type() === 'error' && !isNetworkEcho && !isAllowed(message.text())) {
          problems.push(`console: ${message.text().slice(0, 300)}`);
        }
      });
      page.on('pageerror', (error) => {
        if (!isAllowed(error.message)) {
          problems.push(`page error: ${error.message.slice(0, 300)}`);
        }
      });
      const record = (method: string, url: string, status: number | 'failed'): void => {
        const { pathname } = new URL(url);
        if (pathname.includes(PROXY)) {
          requests.push({ method, path: pathname, signature: `${method} ${signatureOf(pathname)}`, status });
        }
      };
      page.on('requestfinished', async (request) => {
        const response = await request.response();
        const status = response?.status() ?? 'failed';
        record(request.method(), request.url(), status);
        if (typeof status === 'number' && status >= 500 && request.url().includes(PROXY)) {
          const text = `${status} ${request.method()} ${new URL(request.url()).pathname}`;
          if (!isAllowed(text)) {
            problems.push(text);
          }
        }
      });
      page.on('requestfailed', (request) => record(request.method(), request.url(), 'failed'));

      await use();

      const out = path.join(runDir, 'requests');
      fs.mkdirSync(out, { recursive: true }); // pragma: allowlist secret
      const name = `${claimId(testInfo.title)}-${testInfo.project.name}-r${testInfo.repeatEachIndex}.json`;
      fs.writeFileSync(path.join(out, name), JSON.stringify({ title: testInfo.title, requests }, null, 2));
      await saveClip(page, testInfo);
      expect(problems, 'guards: errors seen while this test ran').toEqual([]);
    },
    { auto: true }, // pragma: allowlist secret
  ],
});

/** Opens a page behind Synapse's auth gate. Dev auth signs in on `/login` and redirects back. */
export async function openAuthed(page: Page, url: string): Promise<void> {
  await page.goto(url);
  await page.waitForURL((current) => !current.pathname.startsWith('/login'), { timeout: 90_000 });
}

const SETTLE_TIMEOUT_MS = 10_000;

/**
 * Waits until what a screenshot would show has stopped moving: every open listbox, menu, dialog and tooltip is
 * visible at opacity 1 (its ancestors' opacity included, because poppers fade a wrapper), and no finite animation
 * or transition is running. Infinite animations (spinners) are ignored; `shot()` freezes them when it captures.
 * `overlay`, when given, must also be visible first (the dropdown the spec just opened).
 */
async function settle(page: Page, overlay?: Locator): Promise<void> {
  if (overlay !== undefined) {
    await expect(overlay.first(), 'the overlay to be visible before the screenshot').toBeVisible();
  }
  try {
    await page.waitForFunction(
      () => {
        const overlays = document.querySelectorAll('[role="listbox"], [role="menu"], [role="dialog"], [role="tooltip"]');
        const opaque = [...overlays].every((element) => {
          const style = getComputedStyle(element);
          if (style.display === 'none' || style.visibility === 'hidden') {
            return true; // pragma: allowlist secret
          }
          let opacity = 1;
          for (let node: Element | null = element; node !== null; node = node.parentElement) {
            opacity *= Number.parseFloat(getComputedStyle(node).opacity);
          }
          return opacity >= 0.999;
        });
        const moving = document
          .getAnimations()
          .some((animation) => animation.playState === 'running' && animation.effect?.getComputedTiming().iterations !== Infinity);
        return opaque && !moving;
      },
      undefined,
      { timeout: SETTLE_TIMEOUT_MS },
    );
  } catch {
    throw new Error(
      `shot(): the page did not settle within ${SETTLE_TIMEOUT_MS} ms (an open menu below full opacity, or an animation still running). Fix the spec's wait; do not capture a half-open menu.`,
    );
  }
}

/**
 * Saves `<RUN_DIR>/evidence/<name>-<project>.png` on the first repeat, and attaches it to the report.
 * Waits for the page to settle first (see `settle`), then captures with Playwright's animations disabled.
 */
export async function shot(page: Page, name: string, options: { overlay?: Locator } = {}): Promise<void> {
  const info = test.info();
  if (info.repeatEachIndex !== 0) {
    return;
  }
  await settle(page, options.overlay);
  const file = path.join(runDir, 'evidence', `${name}-${info.project.name}.png`);
  fs.mkdirSync(path.dirname(file), { recursive: true }); // pragma: allowlist secret
  await page.screenshot({ path: file, animations: 'disabled' });
  await info.attach(name, { path: file, contentType: 'image/png' });
}

export { expect };
export type { Locator, Page } from '@playwright/test';
