---
title: "Too many Vitest workers cause false timeout failures"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: investigation
cost: "1-133 false timeout failures per full run"
cause: measured
fix-target: "synapse Vitest config: maxWorkers 50% and a 15 s jsdom timeout"
savings: "Wall time stays about the same"
source: "adlc/SLOW-THINGS.md item 14"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 14, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.**

- Vitest defaults to 13 workers on this 14-thread, 15 W chip, with the default 5 s `testTimeout`.
- The eight full runs failed 133, 95, 65, 20, 1, 28, 48, and 34 tests. Nearly all were `Test timed out in 5000ms` (125 of 133 in the cold run). Every full run but one had failures.
- Every test that failed in all of the first three runs passed when its file ran alone. No test failed in all five quieter runs.
- `--maxWorkers=7`: wall time 198 and 248 s against 216 s at 13 workers, and **1 failure against 20**. The one left (occurrence editor R-EVT-35/37, median 5.2 s) sits right at the limit.
- Per-file times inflate about 5x when every core is busy. 122 tests have a median of 2 to 5 s and 12 are over 5 s even in the quieter runs.

## Cause

**Cause (measured).** More workers than the CPU can feed. The chip has two performance cores and slows down at full load, so tests with a 2 to 5 s median cross the 5 s timeout. The failures are timing, not bugs. For an agent, each red run that is really a timeout costs a whole rerun (3 to 7 minutes) and an investigation of a bug that does not exist.

## Fix

**Status in `SLOW-THINGS.md`.** **Landed (unpushed) 2026-10-28**, `58a2d120`: local `maxWorkers: '50%'` (CI keeps the default), jsdom `testTimeout` 15 s. `npm test` 120.8 s with 0-11 timeouts (median 1.5, n=4) to 117.9 s with 0 failures (n=3). Wall time unchanged; the reruns are gone

**Process change (local fix).** Not applied; proposed in `timing.md`, recommendation 2.

- Set `maxWorkers: '50%'` in `vitest.config.ts` (or `VITEST_MAX_WORKERS=7` locally) and `testTimeout: 15_000` on the two jsdom projects.
- In agent skills: when a full run fails only with `Test timed out`, rerun only the failing files (`npx vitest run <files>`) before treating it as a real failure. Never rerun the whole suite to check a timeout.
- Speed up or split the tests whose median is near the limit, starting with occurrence editor R-EVT-35/37.

**World-class solution.**

- Size workers to the machine and shard across machines. Vitest's guide shows `VITEST_MAX_WORKERS` with `--shard` and the `blob` reporter, merged with `--merge-reports`, and warns that too many workers make the main thread a bottleneck ([Vitest: sharding](https://vitest.dev/guide/improving-performance#sharding)).
- Treat flakiness as a measured property and keep flaky tests off the critical path. Google sees about 1.5% of all test runs report a flaky result; a tool automatically quarantines tests whose flakiness is too high and files a bug for the owner ([Google Testing Blog](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html)). Meta scores each test's flakiness from its normal CI history, opens a ticket when the score rises, and drops deteriorated tests from change-based testing until fixed; it found the floor for unit tests is well below 1% ([Meta: probabilistic flakiness](https://engineering.fb.com/2020/12/10/developer-tools/probabilistic-flakiness/)).
- Deterministic timeouts: set the budget from measured test durations on the target machine, not the framework default, and fail tests that drift toward it.

**Expected savings.** Wall time stays about the same. False red runs drop from dozens of tests to about one, which removes a 3 to 7 minute rerun from nearly every full run.
