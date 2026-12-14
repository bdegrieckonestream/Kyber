---
title: "git worktree add took about 74 seconds"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: pr-verification
cost: "~74 s"
cause: suspected
fix-target: "Ben's Windows laptop: scanner exclusion for the worktree folder"
savings: "Unmeasured; shares item 1's fix"
related:
  - "2026-10-28-trivial-git-and-gh-commands-take-about.md"
  - "2026-10-28-agents-create-worktrees-inside-the-product-repo.md"
source: "adlc/SLOW-THINGS.md item 2"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 2, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.** `git fetch` plus `git worktree add` of the synapse branch took 73.9 s, almost all of it in "Updating files" for 551 files.

## Cause

**Suspected cause (unverified).** Same file-system scanning overhead as item 1, since 551 small files should check out in a few seconds.

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.**

- Same Defender exclusion check as item 1.
- Always create worktrees under one known path (`synapse-worktrees/bdegrieck/<name>`) so a single exclusion covers them.

**Update, 2026-10-28.** That in-repo path is the one to stop using. Worktrees belong under `C:\dev\worktrees` (item 31). Point a scanner exclusion there, not at a `*-worktrees` folder inside the product repo.

**World-class solution.** Put the repo and its worktrees on a Dev Drive. ReFS block cloning and the deferred scan make checkout-heavy work faster; Microsoft measured about 25% on average for clone, build, copy, and package restore ([Visual Studio blog](https://devblogs.microsoft.com/visualstudio/devdrive/)). Large-repo teams also cut the number of files a checkout writes: Scalar and sparse checkout populate only the directories a task needs ([Azure DevOps blog: Scalar](https://devblogs.microsoft.com/devops/introducing-scalar/)). Synapse is small (551 files), so a 74 s checkout points to per-file scanning overhead, not repo size. Check that first.
