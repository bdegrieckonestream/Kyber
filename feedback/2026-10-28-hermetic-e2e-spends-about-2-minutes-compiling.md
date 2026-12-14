---
title: "Hermetic e2e spends about 2 minutes compiling routes and runs on one worker"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: investigation
cost: "418 s, of which 111-162 s is start-up"
cause: measured
fix-target: "synapse hermetic e2e: affected spec while iterating, a second worker"
savings: "1 to 2 minutes of start-up per run"
source: "adlc/SLOW-THINGS.md item 16"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 16, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.**

- `npm run test:e2e:hermetic`: **418 s** (365 to 471 s, n=2). 111 to 162 s of each run passes before the first test starts.
- `playwright.config.ts` starts `next dev` on port 3100, writing to `.next/e2e`, which is wiped before every run. `globalSetup` polls every route until it stops returning 404, then signs in and waits for the proxy route to compile. It runs with `workers: 1` and `fullyParallel: false`.
- Single tests take 4 to 9 s, mostly first-visit compiles and navigation. The `screens` spec alone takes 61 to 75 s. One of the two runs failed one test on a 30 s `toHaveText` timeout.
- It does not reuse the production build CI has just made.

## Cause

**Cause (measured).** `next dev` compiles routes on demand from an empty cache on every run, and one worker runs every spec in sequence.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause measured, fix proposed

**Process change (local fix).** Not applied; proposed in `timing.md`, recommendation 6.

- While iterating, run only the spec for the screen that changed: `npx playwright test e2e/hermetic/<screen>.spec.ts`. Run the full hermetic suite before the PR.
- Point Playwright at the production build (`next build`, then `next start`). This first needs a way around the HTTPS-only backend check. Or keep `.next/e2e` between runs once the stale-404 issue noted in the config is fixed.
- After that, try `workers: 2`. Scenario state is per test through the fixture, but check isolation first.
- Sign in once in setup and reuse the saved browser state, instead of signing in per worker or per test.

**World-class solution.**

- Next.js recommends running Playwright against production code: `npm run build`, then `npm run start` ([Next.js: testing with Playwright](https://nextjs.org/docs/app/guides/testing/playwright)). A production server serves compiled routes, so there is no first-visit compile.
- Playwright runs test files in parallel by default, can run every test in parallel with `fullyParallel: true`, and shards across machines with `--shard` ([Playwright: parallelism](https://playwright.dev/docs/test-parallel), [sharding](https://playwright.dev/docs/test-sharding)). Isolate test data per worker instead of serializing.
- Authenticate once and reuse the saved `storageState` in every test ([Playwright: authentication](https://playwright.dev/docs/auth)).

**Expected savings.** 1 to 2 minutes of start-up per run. A second worker could take another 30 to 40% off the 250 to 290 s test phase (about 1.5 min). Running one spec instead of all of them saves most of the 7 minutes per agent check.
