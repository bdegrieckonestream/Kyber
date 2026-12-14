---
title: "Worktree removal is slow, and an aborted removal keeps running"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: setup
cost: "Tens of minutes; `rmdir` of one `node_modules` 309 s"
cause: measured
fix-target: "worktree cleanup: delete node_modules first, shared package store"
savings: "Tens of minutes per cleanup, plus the manual work after a half-removed worktree"
related:
  - "2026-10-28-npm-ci-failed-3-times-with-enotempty.md"
  - "2026-10-28-dropped-agent-connections-leave-orphaned-processes-that.md"
source: "adlc/SLOW-THINGS.md item 21"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 21, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-005).** The synapse worktrees held about 19 GB, mostly `node_modules`. 17 worktrees were removed over two worker runs, taking tens of minutes. `datatable-typed-tables` showed `prunable` in `git worktree list` while its folder was still on disk. Two other worktrees were re-created at the same paths during cleanup. In the timing audit, `rmdir /s /q` of one `node_modules` took 309 s and left "Access is denied" files (item 12).

## Cause

**Cause.** Many small files in `node_modules`, Windows file handles held by the scanner (item 12), and path length. The aborted-removal part is item 19.

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.**

- Back up before removal (patch, copy of changed files, backup branch, bundle). Never run `git worktree prune` and `remove` at the same time; after any aborted removal, check for running processes or a growing log first (current workaround).
- In `/adlc-clean-worktrees`, delete `node_modules` first (`cmd /c rmdir /s /q`, or `robocopy /MIR` from an empty folder), then `git worktree remove`. Run removals in a background shell with a log, one worktree at a time.
- Evaluate a shared package store so a worktree has little to delete (an idea to evaluate, not a decision).

**World-class solution.** Do not give every worktree its own copy of the dependencies. pnpm's global virtual store makes each worktree's `node_modules` a set of links into one store, so removing a worktree deletes links, not 900 packages ([pnpm + git worktrees](https://pnpm.io/git-worktrees)). Keep repos and worktrees on a trusted [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) so deletes are not held by synchronous scanning (item 12).

**Expected savings.** Tens of minutes per cleanup, plus the manual work after a half-removed worktree.
