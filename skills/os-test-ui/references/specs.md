# Writing os-test-ui specs

Specs live in `<run>\specs\*.spec.ts` and run from the harness (`$home_\harness`). They are evidence, so they follow tighter rules than exploratory clicking. Source: brainstorm PV4 (pin, wait, time out), PV5 (red for the right reason), PV8 (no forced state).

## Rules

- Import from the harness support file: `import { expect, openAuthed, shot, test } from '../../../support/test';`
- Title: `<claim id>: <statement>`. One test per claim; a screen's claims share a file.
- Every expected result is an `expect:` step whose title repeats the plan's `expected` entry. Setup (navigation, waiting for the screen) stays outside `expect:` steps, so a setup failure reads as "blocked", not "fail".
- Locators: `getByRole` with a name, `getByLabel`, then `getByText` with the quoted text. CSS only for chart internals that have no role (say so in a comment). No positional `nth()` unless the order is what the claim is about.
- **Wait on the expected thing**, with web-first assertions (`await expect(locator).toBeVisible()`), never on time. Synapse has no `aria-busy`; some statistics render `–` both while loading and when empty, so never assert a dash until the related request has finished (`page.waitForResponse`).
- **Banned in live specs:** `page.route`, `context.route`, `addInitScript`, `page.evaluate`, `waitForTimeout`, `test.skip`, `test.fixme`, `test.fail`. The auditor greps for the first four plus `waitForTimeout`.
- One `shot(page, '<id>-<moment>')` per moment the reviewer should see. Screenshots are taken on the first replay only and saved per project (`-pr.png`, `-base.png`), so the same spec gives before and after.
- The base build runs the same file. Write the spec for the PR's behavior; on base it should fail at the first `expect:` step that the PR changed. So setup may wait only for what both builds render (put a shared `openX(page, query)` helper at the top of the file); anything the PR added is waited for inside an `expect:` step.
- Counting requests is allowed (`page.on('request', ...)` only listens). Wait for the screen to settle on its expected content before asserting the count, or a late request is missed.
- Import `Page` and `Locator` types from the support file too: `import { type Page, expect, ... } from '../../../support/test';`

## Example

From the PR #107 run (`overview.spec.ts`):

```ts
import { type Page, expect, openAuthed, shot, test } from '../../../support/test';

const APP = '/OneStream_AISDevelopment_v930/forecast/analytics'; // pragma: allowlist secret
const MAIN = 'PennyBlackPreCovid_20261013_214559';

/** Setup shared by both builds: the analytics layout and its Main Project field exist on base too. */
async function openOverview(page: Page, query: string): Promise<void> {
  await openAuthed(page, `${APP}?${query}`);
  await expect(page.getByRole('heading', { name: 'Forecast Analytics', level: 1 })).toBeVisible();
  await expect(page.getByRole('group').filter({ hasText: 'Main Project' }).getByRole('combobox')).toContainText(MAIN);
}

test('C1: one line per selected version, one Actuals line, legend labelled {project name} ~ {version}', async ({ page }) => {
  await openOverview(page, 'project_id=7&buildinfo_id=1&challenger=1');
  const legend = page.getByRole('region', { name: 'Forecast Version' });

  await test.step('expect: the legend has exactly three entries: Actuals and one per project version', async () => {
    await expect(legend.getByRole('button')).toHaveCount(3);
  });
  await shot(page, 'C1-legend');
});
```

## Wait for what both builds render

Put one `<screen>Ready(page, ...)` helper at the top of the spec file (or in `_shared.ts` next to the specs) and call it in every test's setup. It may wait only for elements the **base build also renders**; anything the PR added is waited for inside an `expect:` step. PR #119 used `gridReady(page, total = 2)`: it waited for the table's header and its first `total` rows, which exist on both builds, so a base failure landed in an `expect:` step.

```ts
/** Setup shared by both builds: the grid and its rows exist on base too. */
export async function gridReady(page: Page, total = 2): Promise<void> {
  await expect(page.getByRole('grid')).toBeVisible();
  await expect(page.getByRole('row')).toHaveCount(total + 1); // + header row
}
```

Write it from a base-build screenshot: if the element is not in it, it does not belong in the helper.

## Interaction patterns for coverage cases

From PR #107's follow-up (`coverage.spec.ts`, 19 cases):

- **Toggle both ways.** Click, assert the visible result (a caption, a line count), `shot`, click again, assert it went back, `shot`. Read the switch state from `aria-checked`, a legend entry's from `aria-pressed`.
- **Hover a help icon:** `getByRole('button', { name: '<label> help' }).hover()`, then `getByRole('tooltip')`. Radix opens after a delay; the web-first assertion waits for it.
- **Close one tooltip before opening the next.** A tooltip can stay open over the next button, so a hover-then-hover spec hovers a covered element and times out. Press `Escape` (`page.keyboard.press('Escape')`) and assert `getByRole('tooltip')` has count 0 between two hovers (PR #119).
- **Totals cards have no accessible name.** `getByRole('term')` (a `<dt>`) has none, so match a totals card by its text (`page.getByText('Total targets')` and the number next to it), not by role and name.
- **Switching a mock mode from a spec uses a long timeout.** The harness `actionTimeout` is 15 s and applies to `request.get`; pass `{ timeout: 60_000 }`, or the switch times out when two runs share the engine.
- **Hover a chart point:** move the mouse to a fraction of the plotting area. Recharts snaps to the nearest date, so a fraction is stable across data sizes. Read the card from `.recharts-tooltip-wrapper` (chart internals have no role; say so in a comment).
- **Count drawn lines, not line elements.** Recharts renders each series' `path.recharts-line-curve` before its data arrives, so a plain count passes while the chart is still empty. Count only paths with segments: `path.recharts-line-curve[stroke-dasharray="5 5"]:is([d*="C"], [d*="L"])` (forecast lines are dashed).
- **Screenshot the settled state.** `shot()` itself waits for open menus to reach opacity 1 and for finite animations to end, and captures with animations disabled; pass `{ overlay: page.getByRole('listbox') }` right after opening a dropdown. What it cannot know is the page's data. Before a chart `shot`, wait for the expected number of drawn lines, then for the loading text to be gone. Waiting only for "Loading timeline…" to be absent is not enough: it is briefly absent mid-load, before a challenger's request starts. PR #107's follow-up first captured "three challengers" with one line drawn and the rest loading; the check passed, the image contradicted it, and the run was redone. A table is the same: wait for its loading text ("Loading metrics…") to be gone and then for the cell the claim names to be visible, then `shot`.
- **Settle before you click, too.** A legend click that lands before a line has loaded "hides" a line that was never drawn, and "one line after hiding" passes for the wrong reason (PR #107's C20).
- **Edit spec files with one tool.** Mixing a shell rewrite and an editor tool on the same file lost an edit in PR #107's follow-up. After editing, grep for the change.
- **Check request bodies, not only counts.** `page.on('request')` plus `request.postDataJSON()` listens without forcing anything. Save the bodies under `requests\<id>-bodies-<project>-r<n>.json`: they are the evidence for "every request carries the new granularity".
- **`waitForLoadState('networkidle')` is not a settle point in an SPA.** It fires once per navigation and then resolves at once. Synapse pages go idle about 2.5 s in, before their data queries start (PR #107: options at 2.8 s, last timeseries done at 5.9 s). Settle on what the user sees instead: the last legend entry, the expected number of **drawn** lines, the loading text gone.
- **A request baseline needs a visible settle point.** Before reading "requests so far", wait for the initial load's visible result (all lines drawn). PR #107's C22 went flaky without it: one initial Daily request was counted as sent after the switch to Weekly, though the saved bodies showed the app was right.
- **"Sends no request" is checked at a moment, not over a window.** Without `waitForTimeout` a spec can only check the log once the visible result has settled; a request that starts later is missed. Say so in the report for any absence claim.
- **Do not edit a spec while its run is going.** A failed test restarts the worker, which re-imports the spec file, so later replays would run different code.
- **Every option of a selector:** generate one test per option from a table (`for (const g of GRANULARITIES) test(...)`), each with its own id, caption, and hover-date expectations.
- **Findings may measure layout.** `locator.evaluateAll(...)` that only reads (for example `scrollWidth > clientWidth` for truncated text) is fine in `findings.spec.ts`. Keep it out of claim specs, where the auditor treats `.evaluate(` as forced state.

## Walkthrough specs

A walkthrough is one test per page whose video is the evidence (PR #190). It imports `../../../support/walk` and follows these rules, learned when the first PR #190 run was sent back:

- **Writes, then undo**, per the SKILL.md Guardrails (approved at intake). A page that only rendered tells the reviewer little.
- **Job buttons open their dialog and cancel**: `peekDialog(page, opener, title, shot)`.
- **One filter per table**: `filterOnce(page, table)`. Clicking every column's filter is noise.
- **Tooltips on every button**: `tooltips(page, scope)` per toolbar, top bar and sidebar. The report lists the buttons without one.
- **Settle each sub-view** before the next click: wait for its rows or `gone(page, ['Loading Target builds'])`.
- **Iframes through the UI and inside it**: click the top-bar button that opens the dialog, then `frame(page, '<iframe title>')` for clicks inside. Dash runs only on port 3000 locally (SKILL.md step 6).
- **Dialogs have a hidden X named "Close"** (`@onestack/ui` `DialogContent`), so `press(page, 'Cancel')` matches by exact name inside the dialog.
- **No silent misses.** `step()` records a failed interaction in `walk-misses.jsonl`; the report prints them. Fix locator misses in the dry run.
- **Try each write once while scouting and find its full undo.** Some writes reach further than they look: a holiday feature package also creates a location and attaches it to existing events, and a scheduled prediction is a queued scheduled job. Ask before using a write whose undo leaves residue.
- **Clean up leftovers first.** A failed dry run can leave the created item behind, so each write spec deletes an item with its run-stamp name before it starts, and asserts it is gone at the end.
- **Toggle, don't assume.** When the starting state is unknown (every generator may already be assigned), flip one value, save, then flip it back and save again.
- **Show the app's confirmation, not a reload.** After a save, `notice(page, <the app's message>, shot)` waits for the screen's own success message (Assign shows an inline saved message in the Assignments panel), holds it, and screenshots it. Read the component for the message's text or role. Do not `page.reload()` to prove a write stuck: a reviewer reads the reload as the app refreshing itself. If persistence needs showing, re-open the item through the UI (click another row, then back) and name the step so. Reload only when the screen has no confirmation and no way to re-read, and say "harness reload" in the step label.
- **Every claim spec is a paced walk, not a bare assertion.** A claim spec that only opens a page and asserts records a 2 second clip, which shows nothing. Open with a settled page (`beat` after the load), bring each result into view and point the cursor at it (`locator.scrollIntoViewIfNeeded()`, `hover()`), `beat(page, SHOW)` on it, and type searches with `pressSequentially(text, { delay: 150 })` instead of `fill`. The harness adds a final hold (`OS_TEST_UI_FINAL_HOLD`, default 4 s) before it saves the clip, and the audit caps a claim at "unproven" when no clip of at least `OS_TEST_UI_MIN_CLIP_SECONDS` (default 8) shows it.
- **Hold what appears.** Anything a click opens (dialog, popover, menu, notice) stays on screen for `SHOW` (2.5 s) before the walk closes it or moves on. `press()`, `peekDialog()`, `filterOnce()` and `notice()` already hold; a hand-written open-then-close needs `beat(page, SHOW)` between them.

```ts
import { dialog, filterOnce, notice, open, peekDialog, press, shot, step, test, tooltips } from '../../../support/walk';

test('C4: configure assign', async ({ page }) => {
  test.setTimeout(900_000);
  await open(page, `${APP}/projects/76/model-build/1/configure/assign`, 'configure assign renders its targets grid',
    (p) => p.getByRole('checkbox', { name: /^Select all \d+ filtered targets/ }), ['Loading build state', 'Loading targets']);
  await step(page, 'tooltips: header actions', () => tooltips(page, page.getByRole('main')));
  await step(page, 'Auto-Assign opens its confirm (cancel: it queues a job)', () =>
    peekDialog(page, page.getByRole('button', { name: 'Auto-Assign' }), 'Auto-assign Generators?', 'c4-auto-assign'));
  await step(page, 'filter the grid once', () => filterOnce(page, page.getByRole('table').first()));
  // write and undo: flip one generator on one target, save, and show the panel's saved message; then flip it back
  await step(page, 'change one generator assignment (write)', async () => {
    await box().setChecked(!wasChecked);
    await panel(page).getByRole('button', { name: /^(Append )?Assign/ }).click();
    // SavedConfirmation is an <output> (role status) labelled by its text: "Overrode generator assignments on 1 target with ..."
    await notice(page, panel(page).getByRole('status', { name: /^(Assigned|Overrode|Cleared) / }), 'c4-assign-saved');
  });
});
```

## Synapse locators and waits seen so far

| Screen | Ready when | Useful locators |
| --- | --- | --- |
| Any `(ui)` page | `openAuthed` returned (dev auth redirected back from `/login`) | |
| Forecast Analytics (layout, on base too) | `heading` "Forecast Analytics" level 1; the `group` with text "Main Project" has a `combobox` showing the main project's name | `navigation` "Forecast Analytics pages"; one `checkbox` per project card (main card's is disabled); "Add Project" `combobox` |
| Forecast Analytics Overview (PR #107) | The `region` "Forecast Version" lists one `button` per series (`aria-pressed`, `title` = full label) | `switch` "All Actuals", `switch` "All Benchmark", `button` "All Actuals help" / "All Benchmark help"; `button` "Reset zoom" after a drag; the plot is the first `application` in `main`, the range slider the second; the range caption is exact text like `Mar 21, 2012 – Mar 23, 2012` (en dash); per-project errors are text `"<project name>: <message>"`; granularity is the `combobox` in the `group` "Analysis Granularity" with `option` Daily to Yearly; a project's version picker is the card's `button` named after its selection, opening a `dialog` with `option`s |
| Model Build shell | Each Build Statistics value shows its expected text (values fill in independently) | `footer` "Build Statistics", `navigation` "Project sections" |
