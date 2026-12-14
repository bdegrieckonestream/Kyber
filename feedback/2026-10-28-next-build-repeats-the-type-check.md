---
title: "Next build repeats the type check"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: investigation
cost: "45 s-2.2 min of a 145-200 s build"
cause: measured
fix-target: "synapse next build: ignoreBuildErrors, typecheck stays the gate"
savings: "45 to 130 s per build, locally and in CI"
source: "adlc/SLOW-THINGS.md item 17"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 17, logged in the session "Synapse test-suite timing audit".

**Context.** The timing agent from the previous session timed every command in Synapse's CI gate in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). Its write-up is `docs/worklog/2026-10-28-test-speed-audit/timing.md` in that worktree, with raw logs, Vitest JSON reports, and every timed run in `raw/results.csv` next to it. Machine: Intel Core Ultra 7 165U (15 W laptop part, 2 performance + 8 efficiency + 2 low-power cores, 14 threads), 31.5 GB RAM, Windows 11, SentinelOne, Node 24.13, Vitest 4.1.12, Playwright 1.64.1, Next 16.2.11. Numbers are warm medians of 2 to 5 runs on a loaded machine; ranges are given. CI runs on `ubuntu-latest` (4 vCPU) and will differ.

Run one after another, the whole CI gate takes about **20 minutes** on this laptop (warm medians, lint through e2e, without install). The full Vitest run (225 s), hermetic e2e (418 s), `format:check` (121 s), and the build (145 s) are about 80% of it.

**Observed.** `npm run build`: 200 s cold, 145 s warm (84 to 206 s, n=2). Inside it, Next runs its own TypeScript check with the JavaScript compiler, which took 45 s to 2.2 min. The CI gate has already run `npm run typecheck` (native `tsc` 7, about 36 s) before the build.

## Cause

**Cause.** `next build` type-checks by default, and it uses the JavaScript `typescript` package, not the native compiler the repo's `typecheck` uses.

## Fix

**Status in `SLOW-THINGS.md`.** **Landed (unpushed) 2026-10-28**, `e4d7b839`: `typescript.ignoreBuildErrors: true`; CI still runs `typecheck` before `build`. Build 73.6 s to 42.0 s (median, n=2 before, n=3 after)

**Process change (local fix).** Set `typescript: { ignoreBuildErrors: true }` in `next.config` and keep `npm run typecheck` as a required CI step and in the `AGENTS.md` verification list (it already is). Not applied; proposed in `timing.md`, recommendation 5.

**World-class solution.**

- One type-check gate. Next documents that `ignoreBuildErrors` skips the type-check step entirely and says to make sure type checks run as part of the build or deploy process ([Next.js: typescript config](https://nextjs.org/docs/app/api-reference/config/next-config-js/typescript)). Synapse's required `typecheck` step is that check.
- Cache the build. Persist `.next/cache` between CI runs with `actions/cache` ([Next.js: CI build caching](https://nextjs.org/docs/app/guides/ci-build-caching)). Build systems such as Turborepo replay a task whose inputs have not changed ([Turborepo caching](https://turborepo.dev/docs/crafting-your-repository/caching)).

**Expected savings.** 45 to 130 s per build, locally and in CI.
