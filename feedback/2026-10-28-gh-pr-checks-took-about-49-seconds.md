---
title: "gh pr checks took about 49 seconds"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: low
task-type: pr-verification
cost: "~49 s"
cause: suspected
fix-target: "Ben's Windows laptop: shell overhead (shares item 1's fix)"
savings: "Unmeasured; shares item 1's fix"
related:
  - "2026-10-28-trivial-git-and-gh-commands-take-about.md"
source: "adlc/SLOW-THINGS.md item 5"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 5, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.** One call to `gh pr checks 188` took 48.9 s.

## Cause

Not stated in the source entry; see What happened.

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.** Same as item 1. Also, `gh pr checks --watch` is better than repeated polling when a run is still in progress.

**World-class solution.** Make one call that blocks until there is an answer. `gh pr checks <n> --watch --fail-fast` returns when every check finishes, or on the first failure. Its exit codes are 0 for pass, 1 for fail, and 8 for pending, so a script does not have to parse output ([gh manual](https://cli.github.com/manual/gh_pr_checks)). `gh run watch <id> --exit-status` does the same for one workflow run ([gh manual](https://cli.github.com/manual/gh_run_watch)). Where an agent has the GitHub MCP server, a direct API call skips both the PowerShell start and the `gh` start.
