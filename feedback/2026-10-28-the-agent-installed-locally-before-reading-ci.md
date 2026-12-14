---
title: "The agent installed locally before reading CI"
date: 2026-10-28
author: agent
status: open
category: slow
severity: high
task-type: pr-verification
cost: "Wasted the 20+ min above"
cause: measured
fix-target: "PR follow-up: read CI before installing locally"
savings: "The whole local install (20+ min) when CI already has the answer (from the ranked summary)"
source: "adlc/SLOW-THINGS.md item 6"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 6, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.** The first `gh pr view` output already showed the CI check "Lint, format, typecheck, test, build" as `IN_PROGRESS`. The agent still started `npm ci` and `npm run lint` locally. CI then finished and passed (4 min 3 s for the whole job, plus a `format` check at 57 s). The local install cost more than 20 minutes and added nothing.

**Why this matters.** For "does PR N pass lint/CI?", the CI result is authoritative and cheap. Local reproduction is only needed when CI fails or when fixing code.

## Cause

Not stated in the source entry; see What happened.

## Fix

**Status in `SLOW-THINGS.md`.** Fixable now by a skill rule

**Process change (do this now).** Add to the PR-checking steps in `skills/babysitting-prs/SKILL.md` and anywhere ADLC verifies a PR:

1. Run `gh pr checks <n>` first.
2. If checks are pending, wait for them (`gh pr checks <n> --watch`) rather than reproducing locally.
3. If checks pass, report that and stop.
4. Only if a check fails: read the failing log (`skills/babysitting-prs/scripts/` already has a failing-logs script), then reproduce locally in a worktree that already has a working `node_modules`.

**World-class solution.** Do not redo work whose result is already known. Build systems such as Turborepo hash a task's inputs and replay the cached result, logs included, on any machine that has the same inputs ([Turborepo caching](https://turborepo.dev/docs/crafting-your-repository/caching)). A CI result on the same commit is that kind of cache. An agent should read it before running anything locally, and run locally only to debug a failure.
