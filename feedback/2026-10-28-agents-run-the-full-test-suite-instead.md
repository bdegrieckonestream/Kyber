---
title: "Agents run the full test suite instead of the affected tests"
date: 2026-10-28
author: agent
status: open
category: slow
severity: high
task-type: investigation
cost: "225 s (99-414) against 26-79 s"
cause: measured
fix-target: "agent verify loop: vitest related on changed files"
savings: "3 to 7 minutes per agent check while iterating (225 s median down to 26 to 79 s)"
related:
  - "2026-10-28-too-many-vitest-workers-cause-false-timeout.md"
source: "adlc/SLOW-THINGS.md item 15"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 15, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.**

- `npm test` (all four Vitest projects): 489 s cold, **225 s** warm median (99 to 414 s, n=4). `test:coverage`: 239 s.
- `vitest related --run occurrence-editor-dialog.tsx`: 66 s (2 files, 42 tests). `vitest run --changed` after editing the same component: 79 s, same 2 files.
- A change to a shared module fans out: `vitest related --run src/lib/routing/dash-urls.ts` ran 16 files and 204 tests in 135 s, with 4 timeouts.
- The two node projects alone: 26 s.
- Synapse's `AGENTS.md` lists only full-repo commands (`npm run test:coverage`). ADLC's Tier 3 inner loop runs `just test`, and `ADLC_STOP_VERIFY` can add `test` to the stop hook, which runs the whole suite (`HOOKS.md`).

## Cause

**Cause.** No documented narrow command, so agents default to the full suite on every check. The full suite is also where the false timeouts in item 14 happen.

## Fix

**Status in `SLOW-THINGS.md`.** **Landed (unpushed) 2026-10-28**, `eba63cfc`: `npm run verify:turn` (Oxlint, `vitest related`, typecheck in parallel on files changed since HEAD) runs from the Cursor `stop` and Claude `Stop` hooks; `verify:push` from Husky pre-push. One-file change: 70.6 s (component) and 80.0 s (`dash-urls.ts`) against 82.9 s and 93.8 s for lint:types + typecheck + related in sequence; 5.3 s when nothing changed since the last green run. `verify:push` 127 s (full-test path on this branch)

**Process change (local fix).**

- Add recipes and use them in the inner loop: `just test-related <files>` (`npx vitest related --run <files>`), `just test-changed` (`npx vitest run --changed`), and `just test-node` (`npx vitest run --project node --project node-isolated`) for non-UI changes. Run the full suite once, before the PR.
- In `executing-tasks`, have the inner loop pass the task's changed files to `just test-related` instead of calling `just test`.
- Propose (do not edit) the same three commands for Synapse's `AGENTS.md` and `.cursor/rules/testing.md`, as `timing.md` recommendation 1 suggests.

**World-class solution.**

- Use the module graph to pick tests. `vitest related` and `--changed` both select tests through imports ([Vitest CLI](https://vitest.dev/guide/cli)); the audit confirmed they pick the right files.
- Meta goes further with predictive test selection: a model trained on past changes and results picks tests for each change. It catches more than 99.9% of regressions while running a third of the tests that depend on the changed code. Selecting by build dependencies alone ran about a quarter of all tests per change ([Meta engineering](https://engineering.fb.com/2018/11/21/developer-tools/predictive-test-selection/)).
- Google's TAP cannot test every change individually either, and found that failing tests are generally "closer" to the code they test, which is why running the nearest tests first pays off ([Taming Google-Scale Continuous Testing, ICSE '17](https://research.google/pubs/taming-google-scale-continuous-testing/)). Both companies still run the full set in CI as the backstop.

**Expected savings.** 3 to 7 minutes per agent check while iterating (225 s median down to 26 to 79 s). A change to a shared module still costs about 2 minutes.
