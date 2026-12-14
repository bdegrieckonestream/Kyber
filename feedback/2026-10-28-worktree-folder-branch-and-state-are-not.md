---
title: "Worktree folder, branch, and state are not checked before acting"
date: 2026-10-28
author: agent
status: open
category: slow
severity: medium
task-type: setup
cost: "Six UNKNOWN audit rows; a workspace folder with no worktree behind it; a subagent sent to a nonexistent worktree path (2026-10-29)"
cause: measured
fix-target: "build playbook worker brief: check path, branch and HEAD before acting"
savings: "Unmeasured"
source: "adlc/SLOW-THINGS.md item 22"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 22, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.**

- During the worktree audit and cleanup (B-010), six worktrees in other repos disappeared between the first listing and the scan; new worktrees (`test-speed-audit`, `forecast-analytics-v2`) appeared; `datatable-typed-tables` was re-created at the same path. Six audit rows ended as UNKNOWN and decisions waited on a re-check.
- Folder names do not guarantee the branch. On 2026-10-28 around 21:30, Cursor's workspace still listed `synapse-worktrees/bdegrieck/forecast-react-rollover`, but that folder did not exist; `git worktree list` showed branch `bdegrieck/forecast-react-rollover` checked out in the main `synapse` folder at `6b71f02`. Earlier that day the timing audit had recorded the local branch at `91cd05d`, two commits behind `origin` (`timing.md`). An agent going by folder names would open a missing folder, or assume the wrong commit.
- 2026-10-28/29, preparing AIENG-13684: a subagent was given a worktree path that did not exist and had to search for the real one. Time cost: unmeasured. Same cause; the path in the brief was never checked before dispatch.

## Cause

**Cause.** Folder names are a convention, not enforced. Other tooling or sessions create and remove worktrees (suspected: the Lumen setup; unconfirmed).

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.**

- At the start of any worktree task, check identity: `git -C <path> rev-parse --show-toplevel`, `git -C <path> branch --show-current`, and `git -C <path> rev-parse --short HEAD`, and compare them with the branch and base the task expects. Stop and report on a mismatch.
- Before any destructive step, re-list (`git worktree list --porcelain`) and re-check that one worktree. Anything not in the audit is off limits until the user decides (current workaround).
- While an agent works in a worktree, `git worktree lock --reason "<agent id>"` it, and unlock when done.
- Find out what else on the machine manages worktrees, so ADLC and that tooling do not fight over the same folders.

**World-class solution.** Treat worktree identity as data from git, not a folder name. `git worktree list --porcelain` reports each worktree's path, HEAD, branch, and whether it is locked or prunable in a stable machine-readable form; `git worktree add` refuses a branch already checked out elsewhere; and `git worktree lock --reason` keeps a worktree from being pruned while in use ([git-worktree](https://git-scm.com/docs/git-worktree)).

**Expected savings.** Unmeasured. It avoids redoing a task done on the wrong branch or commit, and decisions made on a stale audit.
