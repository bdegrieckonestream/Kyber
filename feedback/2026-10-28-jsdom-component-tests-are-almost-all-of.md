---
title: "jsdom component tests are almost all of Vitest time"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: investigation
cost: "98% of summed Vitest file time; 30-39 s for one file"
cause: measured
fix-target: "synapse Vitest: split large jsdom files, move DOM-free tests to node"
savings: "Splitting the large files: an estimated 20 to 40% off a full run (45 to 90 s of 225 s), and faster `related` runs that touch those files"
related:
  - "2026-10-28-timings-on-a-loaded-laptop-are-too.md"
source: "adlc/SLOW-THINGS.md item 13"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 13, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.**

- The suite has 284 files and 2,367 tests. The 104 jsdom files (725 tests) account for 851 s of summed file time; the 152 node files take 13 s and the 28 tools files 2 s. jsdom is 98% of the total.
- The two node projects alone run in **26 s** (180 files, 1,642 tests, 69% of all tests). One node file takes 3.9 s; one jsdom file takes 30 to 39 s.
- Per-file overhead (jsdom environment, module import, setup file) is 55 to 70% of worker time across the full runs. Test bodies are 28 to 40%.
- One jsdom file on a quiet machine (feature package dialog, 10 tests): 14.7 s wall, of which import 4.0 s, environment 1.7 s, setup 0.6 s, tests 7.9 s. The import breakdown: `@onestack/sdk-generator` 712 ms, the test file 659 ms, `generator-packages.ts` 1.6 s total, `@onestack/ui` dialog 249 ms, MSW 239 ms, jest-dom 233 ms, the whole `@tabler/icons-react` CommonJS bundle 230 ms, generated `zod.gen.ts` 193 ms.
- The top 15 files are 71% of summed file time and the top 30 are 86%. The events page acceptance file runs its tests in 18.8 s alone but takes 103 s (up to 226 s) inside the full suite. The five largest acceptance files take 50 to 100 s each under load.
- The experimental `fsModuleCache` cut summed transform time from about 190 s to 30-34 s, but wall times of 138, 97, and 196 s were too noisy to call a win.

## Cause

**Cause (measured).** Every jsdom file pays for building a DOM and importing the same heavy UI, SDK, and schema modules. The main `jsdom` project already sets `isolate: false`, yet environment time is still 29 to 43% of the phase total; why is not yet explained (see Open diagnostics). Vitest gives each file to one worker, so the longest file sets the floor for the whole run.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause measured, fix proposed

**Process change (local fix).** Not applied; proposed in `timing.md`, recommendations 3 and 4.

- Split the five largest acceptance files (events page, manage scenarios, manage predict, feature library, AI services log) into 2 or 3 files each by `describe` block.
- Pre-bundle the heavy packages: add `@onestack/ui`, `@tabler/icons-react`, and `@onestack/sdk-generator` to `deps.optimizer.client.include` (Vitest uses the `client` optimizer for jsdom) and enable it. Import the generated SDK pieces a file needs instead of the barrel.
- Move assertions that do not need a DOM (data shaping, URL building, label helpers) into `.test.ts` files, which run in the 26 s node projects.
- Try `happy-dom` on the jsdom project against a copy of the suite, and run `vitest doctor` to see whether the remaining isolated files tolerate `isolate: false`.
- Retry `experimental.fsModuleCache` in a quiet window (item 18).

**World-class solution.**

- Pick the cheapest environment that works. Vitest's own guide puts `jsdom` at 200-500 ms per import against 90-200 ms for `happy-dom`, and says the DOM environment is often the largest cost on DOM-heavy suites. It lists `isolate: false` and `pool: 'vmThreads'` as ways to create the environment once per worker ([Vitest: improving performance](https://vitest.dev/guide/improving-performance)).
- Bundle heavy dependencies once. `deps.optimizer` bundles listed packages into one file with esbuild, because "importing packages with a lot of imports is expensive" and UI libraries are not meant to run in Node ([Vitest: deps.optimizer](https://vitest.dev/config/deps)).
- Browser mode runs component tests in real Chromium through Playwright, with real events instead of simulated ones ([Vitest browser mode](https://vitest.dev/guide/browser/)). It is more faithful, not automatically faster: each run starts a browser, and `vi.spyOn` on module exports does not work there, so it suits a small set of interaction-heavy tests better than a blanket switch.
- Google sorts tests by size, not by unit or integration: small tests run in one process with no I/O or sleeps, and engineers are asked to write the smallest test that covers the behavior, because small tests are faster and more deterministic ([Software Engineering at Google, ch. 11](https://abseil.io/resources/swe-book/html/ch11.html)). For Synapse, that means most behavior is checked in node tests, with a few short jsdom acceptance tests per screen.

**Expected savings.** Splitting the large files: an estimated 20 to 40% off a full run (45 to 90 s of 225 s), and faster `related` runs that touch those files. Pre-bundling: an estimated 10 to 20% off jsdom time. Both are estimates from the phase breakdown, not measured.
