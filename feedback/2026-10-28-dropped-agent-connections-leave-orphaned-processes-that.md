---
title: "Dropped agent connections leave orphaned processes that block a restart"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: setup
cost: "Two runs interrupted; ENOTEMPTY and \"file in use\" from leftovers"
cause: measured
fix-target: "build playbook worker brief: run lock with agent id and PIDs"
savings: "Minutes to tens of minutes per interrupted run (unmeasured): the 31.8 s ENOTEMPTY and its cleanup, the \"file in use\" removal failure, and the turns spent diagnosing a resume"
related:
  - "2026-10-28-polling-backgrounded-commands-wastes-round-trips.md"
  - "2026-10-28-npm-ci-failed-3-times-with-enotempty.md"
source: "adlc/SLOW-THINGS.md item 19"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 19, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.**

- Two long worker runs ended mid-task (B-004): one with "Connection failed repeatedly", the other with "Agent turn stopped after repeated resume attempts made no progress". Both had finished a large part of the work; real state on disk (backup folders, installed files) showed how far. The cleanup worker had been running long `git worktree remove` calls over `node_modules`.
- During the synapse cleanup (B-005), the removal script kept running after the tool reported it aborted. A later `git worktree prune` ran while it was still removing `regression-fixes`, which explains a "file in use" error.
- In the timing audit, an orphaned `npm ci` from an interrupted earlier session was still writing to `node_modules` and caused the first ENOTEMPTY (item 12). Dropped connections also replayed tool calls, so some commands ran twice; one replayed Vitest run hung for 1,742 s (`timing.md`).

## Cause

**Cause.** An aborted or dropped tool call does not stop the process it started. Nothing records which processes belong to which agent, so a resumed or new agent cannot tell its own leftovers from another agent's live work. Long single tool calls are the common factor (unconfirmed).

## Fix

**Status in `SLOW-THINGS.md`.** Workaround (short tool calls); run lock proposed

**Process change.**

- Each agent writes `.adlc/run.lock` in the worktree it works in: agent id, start time, last heartbeat, and the PID and command of every long-running process it starts (`npm`, `vitest`, `next dev`, `git worktree remove`). Keep `.adlc/` out of git through the user's global ignore file, not the repo.
- On resume, read the lock first. Own agent id: kill your own listed PIDs that are still running, then continue. Another agent's lock with a fresh heartbeat: stop and report. A stale lock from another agent: report to the user before killing anything.
- Keep the B-004 workaround: tool calls under about 60 s; slower work in a background shell with a log and an `^EXIT=` line (item 7); idempotent steps; after any worker error, inspect real state on disk before resuming with a narrower brief.
- Put the lock and the workaround into the worker brief template in `execution-orchestration` (B-004's proposed fix: write progress to disk as you go, one item at a time, skip anything stuck more than a few minutes and report it).

**World-class solution.**

- Tie child processes to their owner. On Windows, a job object groups processes; children join their parent's job by default, and with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` closing the job's last handle terminates every process in it ([Microsoft Learn: job objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)). A runner that starts each agent's commands in a job cannot leave orphans when the agent dies.
- Make ownership visible and exclusive. Bazel runs one server per output base; a second concurrent command blocks or fails fast on the lock (`--block_for_lock`), and the server process is named after its workspace so you can find it ([Bazel: client/server](https://bazel.build/run/client-server)).

**Expected savings.** Minutes to tens of minutes per interrupted run (unmeasured): the 31.8 s ENOTEMPTY and its cleanup, the "file in use" removal failure, and the turns spent diagnosing a resume.
