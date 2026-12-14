---
title: "Timings on a loaded laptop are too noisy to compare"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: low
task-type: investigation
cost: "Same command varies up to 4x"
cause: measured
fix-target: "timing method: repeat runs, report medians, record load"
savings: "No direct time saving"
related:
  - "2026-10-28-parallel-agents-collide-on-ports-caches-and.md"
source: "adlc/SLOW-THINGS.md item 18"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 18, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.**

- Total CPU sat near 85% before any test ran (Cursor, other agent sessions, Snagit, SentinelOne). Two Cursor helpers, the Pyright language server and an extension host, had used 600 s and 544 s of CPU since the afternoon.
- The same command varied up to 4x: full Vitest 99 to 414 s. Prettier took 121 s in the timing agent's runs and 22 s in a quieter window.
- The `fsModuleCache` experiment cut transform time about 6x, but wall times of 97 to 196 s hid any real difference. One replayed run hung for 1,742 s and was excluded.
- The timing agent and the lint-diagnosis agent ran at the same time, so each slowed the other's measurements.

## Cause

**Cause.** A shared, power-limited laptop running several agents and an EDR scanner. The 15 W chip slows down at full load, so parallel work makes every timing worse.

## Fix

**Status in `SLOW-THINGS.md`.** Open, process change proposed

**Process change.**

- Never run two timing or verification sessions at once on this machine (already a standing rule below; this adds the reason). Make benchmark runs an exclusive task with a machine-wide lock, as item 24 proposes for e2e runs.
- Run each variant at least 5 times, back-to-back in A/B pairs, and report median and range. Record the CPU load next to each timing.
- Before timing, close or disable Pyright and other language servers that the task does not need, plug in, and use the best-performance power mode.
- Re-time promising experiments (`fsModuleCache`, pool `threads`, happy-dom) in a quiet window before deciding.

**World-class solution.**

- Measure with a tool that repeats runs and reports spread. hyperfine runs warm-up runs, repeats each command, reports mean, standard deviation, and range, warns about statistical outliers, and exports JSON ([hyperfine](https://github.com/sharkdp/hyperfine)).
- Control the machine. LLVM's benchmarking guide says to run several times to recognize noise, stop other processes and services, and turn off frequency scaling and Turbo Boost; with cores reserved for the benchmark, variance drops below 0.1% ([LLVM: benchmarking tips](https://llvm.org/docs/Benchmarking.html)). A laptop cannot do this, so decisions about small gains belong on a dedicated runner.
- Track timings over time instead of in one-off audits. Upload Vitest and Playwright JSON reports from every CI run as artifacts and chart them. Chromium runs a dedicated performance dashboard for exactly this, with automatic bisection of regressions ([Chrome Performance Dashboard](https://chromium.googlesource.com/catapult/+/HEAD/dashboard/README.md)).

**Expected savings.** No direct time saving. It prevents wrong decisions, such as dropping a change that really helps (`fsModuleCache`) or adopting one that only looked faster.
