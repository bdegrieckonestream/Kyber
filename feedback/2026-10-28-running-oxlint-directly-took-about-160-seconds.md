---
title: "Running oxlint directly took about 160 seconds and failed"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: pr-verification
cost: "~160 s, then failed"
cause: suspected
fix-target: "agent behavior: fix the install before calling package binaries"
savings: "Unmeasured"
related:
  - "2026-10-28-npm-ci-in-a-new-worktree-is.md"
source: "adlc/SLOW-THINGS.md item 4"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 4, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.** `node node_modules/oxlint/bin/oxlint --deny-warnings` ran 161 s, then failed with `Failed to find tsgolint executable`. The `oxlint-tsgolint` package and its `win32-x64` binary were present, so this is most likely a side effect of the incomplete install from item 3 (missing `.bin`), not a separate problem. Not confirmed.

## Cause

Not stated in the source entry; see What happened.

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.** Do not work around a broken install by calling package binaries directly. Fix the install first, or use CI.

**World-class solution.** Most of Oxlint's time in Synapse goes to type-aware linting (tsgolint), not to Oxlint itself. On a quiet machine the whole run takes about 6 s. Fast teams run syntax-only lint on every save and commit, and leave the type-aware pass to CI or a pre-push hook. Oxlint's [type-aware guide](https://oxc.rs/docs/guide/usage/linter/type-aware.html) documents `--debug timings` for finding expensive rules. Item 9 has the measurements.
