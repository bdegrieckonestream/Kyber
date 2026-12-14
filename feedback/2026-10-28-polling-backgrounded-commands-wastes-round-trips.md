---
title: "Polling backgrounded commands wastes round trips"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: pr-verification
cost: "Several extra round trips"
cause: measured
fix-target: "skills that wait on background commands: match a line only the finished job prints"
savings: "Unmeasured; several extra round trips per backgrounded command"
source: "adlc/SLOW-THINGS.md item 7"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 7, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.** After commands were sent to the background, the agent read terminal files repeatedly, slept in the shell (which itself was backgrounded again), and waited in several steps. Each step was a model turn.

## Cause

Not stated in the source entry; see What happened.

## Fix

**Status in `SLOW-THINGS.md`.** Fixable now by a skill rule

**Process change.**

- Use the dedicated wait tool for backgrounded jobs. Do not `Start-Sleep` in the shell.
- Redirect long commands to a log file with an exit code line, so one read answers "did it work and why not".
- Start independent slow jobs (CI check, worktree creation, install) together in one turn instead of one after another.

**World-class solution.** Wait on events, not on a timer. Use commands that block until done (`gh pr checks --watch`, `gh run watch --exit-status`), or a wait tool that wakes on a regex match in the output. Turn long jobs into "write a log plus an exit-code line" so one read gives the answer. One trap seen on 2026-10-28: a wait regex like `DONE` also matches the echoed command line, so the wait returns at once. Match a line anchor that only the finished job prints, for example `^EXIT=`.
