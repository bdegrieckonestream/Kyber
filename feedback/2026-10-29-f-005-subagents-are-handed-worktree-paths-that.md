---
title: "Subagents are handed worktree paths that do not exist"
date: 2026-10-29
author: bdegrieck
status: open
category: friction
severity: medium
task-type: ticket-preparation
related:
  - "2026-10-28-worktree-folder-branch-and-state-are-not.md"
source: "adlc/FEEDBACK.md F-005"
---

## What happened

From Ben's ADLC `FEEDBACK.md`, F-005, recorded while preparing AIENG-13684 through refine, plan and breakdown. One ticket took many human questions across the three stages. The entries below come from that single session.

**Affects.** `/adlc-refine`, `/adlc-plan`, `refining-issues`, `technical-planning`

A worktree path given to a worker did not exist, and the worker had to find the real one itself.

## What was wanted

Have refine and plan verify paths with `git worktree list` before dispatching a subagent, and pass the verified path.

**Effort to benefit (guess).** Low effort / Medium benefit
