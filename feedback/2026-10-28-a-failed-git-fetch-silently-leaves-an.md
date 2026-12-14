---
title: "A failed git fetch silently leaves an old base"
date: 2026-10-28
author: agent
status: open
category: slow
severity: medium
task-type: setup
cost: "Unmeasured; one audit ran on a cached base"
cause: measured
fix-target: "build playbook worker brief: retry fetch, report the base SHA"
savings: "Unmeasured"
source: "adlc/SLOW-THINGS.md item 23"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 23, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.** In the timing audit, that day's `git fetch` failed with a connection reset, so the worktree was based on the `origin` ref from the previous fetch (`6b71f02`). The agent noticed and wrote it down in `timing.md`, but nothing stopped the work or flagged it in the result. Item 2's worktree creation also depends on a fetch.

## Cause

**Cause.** Fetch failure is not treated as a failure. The base SHA is not part of what an agent reports.

## Fix

**Status in `SLOW-THINGS.md`.** Open

**Process change.**

- In ADLC's worktree-creation step: retry `git fetch` up to 3 times with backoff. If it still fails, continue only with a visible warning.
- Report the base in every result and PR body: `git log -1 --format="%h %cI" origin/<branch>`, plus whether the fetch succeeded.
- Fail closed, as the `babysitting-prs` scripts already do: an unknown base is reported as UNKNOWN, never as current.

**World-class solution.** Retry transient failures with capped exponential backoff and jitter, limit the number of attempts, and then surface the failure instead of hiding it ([AWS Builders' Library: timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)). ADLC's own rule for PR scripts is the same idea: a failed poll yields UNKNOWN, because a false "all clear" is the most dangerous result.

**Expected savings.** Unmeasured. It avoids an audit or task built on a stale base, and the rework once someone notices.
