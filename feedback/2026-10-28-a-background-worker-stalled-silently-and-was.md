---
title: "A background worker stalled silently and was reported as running"
date: 2026-10-28
author: agent
status: open
category: slow
severity: high
task-type: setup
cost: "40+ min with no output"
cause: suspected
fix-target: "build playbook worker brief: heartbeat, silence counts as failure"
savings: "About 40 minutes per stall, the time it took a human to notice"
related:
  - "2026-10-28-dropped-agent-connections-leave-orphaned-processes-that.md"
source: "adlc/SLOW-THINGS.md item 20"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 20, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-003).** The first ADLC port worker's log had 3 entries; the last write was at 13:51. It had started with a broad `Glob` over the whole bundle and `~/.cursor`, then wrote nothing for 40+ minutes. The coordinator kept saying it was running and found out only when the user asked. A later attempt to resume it failed with "not found". No files appeared under `~/.cursor` until a replacement worker ran.

## Cause

**Cause (unconfirmed).** The stall followed a very broad directory glob. The coordinator had no liveness signal, so "launched" was reported as "running".

## Fix

**Status in `SLOW-THINGS.md`.** Workaround (brief rules); heartbeat proposed

**Process change.**

- Worker briefs forbid broad `Glob`/`Grep` over whole trees, require files written as work proceeds, and require the worker to stop and report after a few minutes with no output (current workaround).
- The coordinator checks the log's last-write time and files on disk before telling the user a worker is running (current workaround).
- `execution-orchestration` records start time and last activity per worker (the heartbeat in item 19's run lock) and treats a long silence as a failure, not a wait. Worker state stays on disk so a replacement can continue.

**World-class solution.** Probe for progress, not for existence. Kubernetes separates liveness from readiness: a liveness probe catches a process that is running but unable to make progress, and the kubelet restarts it after a set number of failures; a startup probe gives slow starters time first ([Kubernetes: liveness, readiness, and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)). For agents, the probe is "has the log or the heartbeat changed in N minutes".

**Expected savings.** About 40 minutes per stall, the time it took a human to notice.
