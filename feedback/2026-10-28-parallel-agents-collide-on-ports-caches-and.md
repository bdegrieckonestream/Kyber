---
title: "Parallel agents collide on ports, caches, and files"
date: 2026-10-28
author: agent
status: open
category: slow
severity: medium
task-type: setup
cost: "Lint and format failed on another agent's files"
cause: measured
fix-target: "parallel runs: exclusive e2e and benchmark tasks, per-worktree ports"
savings: "Unmeasured"
related:
  - "2026-10-28-timings-on-a-loaded-laptop-are-too.md"
  - "2026-10-28-dropped-agent-connections-leave-orphaned-processes-that.md"
source: "adlc/SLOW-THINGS.md item 24"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 24, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.**

- Synapse's `playwright.config.ts` hard-codes port 3100 for `next dev` and 4010 for the fake Xperiflow, sets `reuseExistingServer: false`, and deletes `.next/e2e` before each run. So two hermetic e2e runs cannot run on one machine at once: the second cannot bind the ports, and in the same worktree it wipes the first run's build output. Not yet seen as a failure; this is from reading the config.
- The timing agent and the lint-diagnosis agent shared the `test-speed-audit` worktree. The timing agent's `raw/*.json` and `raw/*.mjs` made `format:check` and `lint` fail for the other agent (`format-lint-speed.md`). Each agent's CPU load also distorted the other's timings (item 18).

## Cause

**Cause.** The tools assume one user per machine and per worktree. Nothing stops a second agent from starting the same exclusive work.

## Fix

**Status in `SLOW-THINGS.md`.** Open, fix proposed. **Landed (unpushed) 2026-10-28**, `dabb63a0`, for the file part only: Prettier and Oxlint ignore `docs/worklog/**/raw/`

**Process change.**

- Exclusive tasks: benchmark runs and hermetic e2e take a machine-wide lock (for example `%LOCALAPPDATA%\adlc\locks\e2e.lock` holding the agent id) and wait or report when it is held.
- One agent per worktree, enforced by the run lock from item 19.
- Per-worktree port offsets: propose to Synapse that the e2e ports come from environment variables (`FAKE_XPERIFLOW_PORT` is already passed to the fake server) with a default plus an offset per worktree. Propose only; do not edit.
- Agents write scratch output outside lint and format globs, as the lint-diagnosis agent did with `node_modules/.cache/speed-audit/`.

**World-class solution.**

- Serialize exclusive work by name. GitHub Actions concurrency groups allow at most one running job per group; others wait as pending ([GitHub: control concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)).
- Give parallel workers their own resources. Playwright exposes a per-worker index for isolating data and ports, and named test locks so tests that share a resource never run at once ([Playwright: parallelism](https://playwright.dev/docs/test-parallel)).

**Expected savings.** Unmeasured. It avoids e2e runs that fail to start or test another run's output, lint failures on another agent's files, and timings that cannot be compared.
