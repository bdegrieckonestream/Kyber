---
title: "Typecheck takes 36 to 69 seconds and does not seem to get faster when warm"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: investigation
cost: "36-69 s (6-20 s quiet)"
cause: measured
fix-target: "synapse CI: cache tsconfig.tsbuildinfo"
savings: "About 15 s per CI run"
source: "adlc/SLOW-THINGS.md item 11"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 11, logged in the session "Synapse verification speed audit".

**Context.** A timing agent measured Synapse's verification commands in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). A second agent diagnosed the static checks. It ran each tool directly and through `npm run`, turned parts on and off in back-to-back pairs, and repeated each variant at least twice. Vitest from the timing agent kept the CPU at 100% for most of the session. The full write-up, with measurement tables and the proposed config diffs (not applied), is in that worktree at `docs/worklog/2026-10-28-test-speed-audit/format-lint-speed.md`.

Load mattered more than any setting. In a quieter window, the same commands ran 3 to 6 times faster than in the timing agent's runs (Prettier 22 s against 121 s). Two Cursor helper processes had used 600 s and 544 s of CPU since the afternoon: the Pyright language server and an extension host.

**Observed.** Timing agent: 45.2 s cold, then 36.1 and 68.6 s warm, and later 35.7 s cold with 15.2 and 18.4 s warm. Measured separately in one window:

- `next typegen`: 2.9 to 4.2 s.
- Warm incremental `tsc --noEmit`: 6.4 to 10.5 s wall time; tsc reports 4.1 to 8.5 s, of which checking is 0.04 s.
- `tsc --incremental false`: 26.1 s; tsc reports 22.0 s, of which checking is 19.9 s.

## Cause

**Cause (measured).** The incremental cache works: `tsconfig.json` has `"incremental": true`, and the warm check is 3 to 5x faster than the cold one in the same window. The apparent "no warm speedup" came from load. The timing agent's warm runs overlapped heavy Vitest runs. CI never benefits, because every run starts without `tsconfig.tsbuildinfo`.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cache works locally; CI cache proposed

**Process change (local fix).** Nothing to change locally besides load. In CI, restore and save `tsconfig.tsbuildinfo` with `actions/cache`, keyed on `package-lock.json`, `tsconfig.json`, and the commit, with a prefix restore key.

**World-class solution.** Use the native TypeScript 7 compiler (Synapse already does), keep incremental state between runs, and restore it in CI. On TypeScript 7, a restored build-info file still pays off after a fresh checkout ([ZeroExp](https://zeroexp.dev/library/typescript-ci-typecheck)). Larger repos split into project references and run `tsc -b`, so unchanged projects are skipped ([TypeScript: incremental](https://www.typescriptlang.org/tsconfig/incremental.html)).

**Expected savings.** About 15 s per CI run. Locally, about 20 to 50 s once load is fixed, with no config change.
