/**
 * Walkthrough helpers for page videos (references/specs.md, "Walkthrough specs"). This file is the only place a
 * spec may pace with `waitForTimeout` or install the cursor overlay with `addInitScript`: both change only what the
 * video shows, never app state. Run-folder specs import these helpers and stay free of the banned calls.
 *
 * - `step` runs one interaction. A failure is recorded in `<RUN_DIR>/walk-misses.jsonl` and the walk goes on, so a
 *   reviewer still sees the rest of the page; the report lists every miss. A counted run should have none.
 * - `tooltips` hovers every enabled button in a scope and records its tooltip text (or `null`) in
 *   `<RUN_DIR>/tooltips.jsonl`, so the report can show which controls have no tooltip.
 */
import fs from 'node:fs';
import path from 'node:path';

import { type Locator, type Page, expect, openAuthed, shot, test } from './test';

const runDir = process.env.RUN_DIR ?? '';
export const BEAT = 1200;
/** How long anything that just appeared (dialog, popover, saved notice) stays on screen before the walk moves on. */
export const SHOW = 2500;

function claimOf(): string {
  return test.info().title.split(':')[0].trim();
}

function record(file: string, entry: Record<string, unknown>): void {
  if (test.info().repeatEachIndex !== 0 && process.env.OS_TEST_UI_LABEL !== 'dryrun') {
    return;
  }
  fs.appendFileSync(path.join(runDir, file), `${JSON.stringify({ claim: claimOf(), label: process.env.OS_TEST_UI_LABEL, ...entry })}\n`);
}

/** Holds the frame so a viewer can follow. Presentation only. */
export async function beat(page: Page, ms: number = BEAT): Promise<void> {
  await page.waitForTimeout(ms);
}

/** A red dot that follows the mouse and pulses on click, so the video shows where the walk is. Presentation only. */
export async function installCursor(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const install = (): void => {
      if (document.getElementById('walk-cursor') !== null || document.body === null) {
        return;
      }
      const dot = document.createElement('div');
      dot.id = 'walk-cursor';
      dot.style.cssText =
        'position:fixed;z-index:2147483647;pointer-events:none;width:18px;height:18px;border-radius:50%;background:rgba(239,68,68,.55);border:2px solid #ef4444;left:-40px;top:-40px;transform:translate(-50%,-50%);transition:transform .12s';
      document.body.appendChild(dot);
      document.addEventListener('mousemove', (event) => {
        dot.style.left = `${event.clientX}px`;
        dot.style.top = `${event.clientY}px`;
      }, true); // pragma: allowlist secret
      document.addEventListener('mousedown', () => { dot.style.transform = 'translate(-50%,-50%) scale(1.8)'; }, true); // pragma: allowlist secret
      document.addEventListener('mouseup', () => { dot.style.transform = 'translate(-50%,-50%) scale(1)'; }, true); // pragma: allowlist secret
    };
    document.addEventListener('DOMContentLoaded', install);
    install();
  });
}

/**
 * Opens `route`, then waits inside `expect: <expected>` for `ready` and for every `settled` loading label to be gone.
 * `expected` must be the plan's `expected` entry, word for word.
 */
export async function open(
  page: Page,
  route: string,
  expected: string,
  ready: (page: Page) => Locator,
  settled: string[] = [],
): Promise<void> {
  await installCursor(page);
  await openAuthed(page, route);
  await test.step(`expect: ${expected}`, async () => {
    await expect(ready(page)).toBeVisible({ timeout: 120_000 });
    await gone(page, settled);
  });
  await beat(page, 2500);
}

/** Waits until no loading status with one of these names is on the page (RegionLoading renders `status`). */
export async function gone(page: Page, labels: string[], timeout: number = 90_000): Promise<void> {
  for (const label of labels) {
    await expect(page.getByRole('status', { name: label }).or(page.getByLabel(label, { exact: true }))).toHaveCount(0, { timeout }); // pragma: allowlist secret
  }
}

/** One interaction. A failure is a recorded miss, not a stop. */
export async function step(page: Page, label: string, action: () => Promise<void>, after: number = BEAT): Promise<boolean> {
  let ok = true; // pragma: allowlist secret
  try {
    await test.step(label, action, { timeout: 45_000 });
  } catch (error) {
    ok = false; // pragma: allowlist secret
    const text = error instanceof Error ? error.message : String(error);
    record('walk-misses.jsonl', { step: label, error: text.replace(/\u001b\[\d+m/g, '').slice(0, 700) });
  }
  await beat(page, after);
  return ok;
}

/** A real dialog: Radix popovers also carry role=dialog, so only the one with a title heading counts. */
export function dialog(page: Page, title?: string | RegExp): Locator {
  const all = page.getByRole('dialog').or(page.getByRole('alertdialog'));
  return title === undefined ? all.last() : all.filter({ has: page.getByRole('heading', { name: title }) }).last();
}

/**
 * Clicks a button inside the open dialog by exact name (dialogs also carry a hidden X named "Close"). Holds first,
 * so the video shows what the dialog says before it closes.
 */
export async function press(page: Page, name: string, title?: string | RegExp, hold: number = SHOW): Promise<void> {
  await beat(page, hold);
  await dialog(page, title).getByRole('button', { name, exact: true }).last().click(); // pragma: allowlist secret
}

/**
 * Waits for the app's own confirmation of a write (a saved message, toast, or status), holds it on screen, and
 * screenshots it. This is the evidence a write worked; do not reload the page to prove it.
 */
export async function notice(page: Page, message: Locator, shotName: string): Promise<void> {
  await expect(message).toBeVisible({ timeout: 30_000 });
  await message.scrollIntoViewIfNeeded();
  await shot(page, shotName);
  await beat(page, SHOW);
}

/** Opens a dialog from `opener`, waits for `title`, holds, screenshots, then leaves with `leave` (default Cancel). */
export async function peekDialog(
  page: Page,
  opener: Locator,
  title: string | RegExp,
  shotName: string,
  leave: string = 'Cancel',
): Promise<void> {
  await opener.click();
  await expect(dialog(page, title)).toBeVisible({ timeout: 20_000 });
  await beat(page, 600);
  await shot(page, shotName);
  await press(page, leave, title);
  await expect(dialog(page, title)).toHaveCount(0, { timeout: 15_000 });
}

/** Opens ONE column filter of a table, shows its values, then closes it. One per table is enough. */
export async function filterOnce(page: Page, table: Locator): Promise<void> {
  const button = table.getByRole('button', { name: /^Filter / }).first();
  await button.scrollIntoViewIfNeeded();
  await button.click();
  await expect(page.getByPlaceholder(/^Search /).or(page.getByRole('textbox', { name: /^Search .* values$/ })).first()).toBeVisible();
  await beat(page, SHOW);
  await page.keyboard.press('Escape');
}

/** Hovers visible buttons in `scope` (recording up to `cap`) and records each tooltip's text, or null when none opens. */
export async function tooltips(page: Page, scope: Locator, cap: number = 20): Promise<void> {
  const buttons = scope.getByRole('button');
  const total = Math.min(await buttons.count(), 80);
  let recorded = 0;
  for (let index = 0; index < total && recorded < cap; index += 1) {
    const button = buttons.nth(index);
    if (!(await button.isVisible())) {
      continue;
    }
    // A hovered tooltip can re-render its trigger, so read the name from the DOM in one short call.
    const name = await button
      .evaluate((element) => (element.getAttribute('aria-label') ?? element.textContent ?? '').trim().slice(0, 80), undefined, { timeout: 3000 })
      .catch(() => null);
    // Column filter buttons are covered by `filterOnce`, and the Next.js dev overlay is not the app.
    if (name === null || name.startsWith('Filter ') || name === 'Open Next.js Dev Tools') {
      continue;
    }
    await page.keyboard.press('Escape');
    await page.mouse.move(0, 0);
    await expect(page.getByRole('tooltip')).toHaveCount(0, { timeout: 2000 }).catch(() => undefined);
    await button.hover({ force: true, timeout: 5000 }).catch(() => undefined); // pragma: allowlist secret
    // A closing tooltip from the previous hover can still be in the DOM with no text, so wait for one with text.
    const tip = page.getByRole('tooltip').filter({ hasText: /\S/ }).first();
    const shown = await tip.waitFor({ state: 'visible', timeout: 2000 }).then(() => true, () => false); // pragma: allowlist secret
    const text = shown
      ? (await tip.innerText({ timeout: 3000 }).catch(() => '')).trim()
      : await button.getAttribute('title', { timeout: 3000 }).catch(() => null);
    record('tooltips.jsonl', { button: name, tooltip: text, kind: shown ? 'tooltip' : text === null ? 'none' : 'title' });
    recorded += 1;
    await beat(page, shown ? 900 : 300);
  }
  await page.keyboard.press('Escape');
}

/** An iframe by title, for clicks inside a Dash web app. */
export function frame(page: Page, title: string): ReturnType<Page['frameLocator']> {
  return page.frameLocator(`iframe[title="${title}"]`);
}

export { expect, shot, test };
export type { Locator, Page };
