---
title: "Oxlint takes about 40 seconds"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: investigation
cost: "37 s (8-10 s quiet)"
cause: measured
fix-target: "synapse lint: type-aware rules at push and in CI only"
savings: "About 30 s per local lint run under load (about 6 s quiet)"
source: "adlc/SLOW-THINGS.md item 9"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 9, logged in the session "Synapse verification speed audit".

**Context.** A timing agent measured Synapse's verification commands in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). A second agent diagnosed the static checks. It ran each tool directly and through `npm run`, turned parts on and off in back-to-back pairs, and repeated each variant at least twice. Vitest from the timing agent kept the CPU at 100% for most of the session. The full write-up, with measurement tables and the proposed config diffs (not applied), is in that worktree at `docs/worklog/2026-10-28-test-speed-audit/format-lint-speed.md`.

Load mattered more than any setting. In a quieter window, the same commands ran 3 to 6 times faster than in the timing agent's runs (Prettier 22 s against 121 s). Two Cursor helper processes had used 600 s and 544 s of CPU since the afternoon: the Pyright language server and an extension host.

**Observed.** Timing agent: median 37.5 s. Direct runs ranged from 5.9 s (quiet) to 93 s (full CPU), median 36.1 s. The file walk is correct (905 files in 1.5 s). `--debug timings` printed nothing in oxlint 1.88.0 here, so costs were found by turning each part off.

## Cause

**Cause (measured).** Type-aware linting is 75 to 85% of the time. `typeAware: true` comes from `@onestack/config`'s base config. On every run, tsgolint type-checks the whole TypeScript program (3,407 files), with no incremental cache. That duplicates the work `typecheck` does, and it is the part that slows most under load. Same-window medians:

- Everything on: 36.3 s.
- JS plugins off: 23.0 s.
- Type-aware off: 4.7 s.
- Both off: 5.2 s.
- Quiet window: 2.7 s with type-aware off, 5.0 s with it on.

Loading the `.mts` config costs about 1.3 s of Node start-up. The 25 custom JS-plugin rules cost 0 to 5 s.

## Fix

**Status in `SLOW-THINGS.md`.** **Landed (unpushed) 2026-10-28**, `0bf1bbc7` in `C:\dev\worktrees\synapse\test-speed-audit`: `lint` runs without type-aware rules, new `lint:types` in CI and pre-push. `lint` 9.0 s to 2.5 s (median of 2, quieter window); `lint:types` 6.7 s. Same findings as the old `lint` on a probe and the whole repo

**Process change (local fix).** Set `options: { ...baseOxlintConfig.options, typeAware: false }` in `oxlint.config.mts`. Add `"lint:types": "oxlint --type-aware --deny-warnings"`, and run it in CI's Lint step and in a `.husky/pre-push` hook. Verified: with the config off, the type-aware rules are skipped without error. Adding `--type-aware` on the command line brings back the same findings as today's config.

**World-class solution.** Split lint into a fast syntax pass on every save and commit, and a type-aware pass at push and in CI. Profile with per-rule timings ([Oxlint type-aware guide](https://oxc.rs/docs/guide/usage/linter/type-aware.html)). Keep type-aware rules few, because each one needs the type checker. tsgolint is already 12 to 18x faster than typescript-eslint ([tsgolint v7](https://oxc.rs/blog/2026-07-22-type-aware-linting-stable)), but it still pays for a full program build on every run.

**Expected savings.** About 30 s per local lint run under load (about 6 s quiet). Commits through lint-staged get faster too.
