---
title: "Four fresh-context plan review rounds, each followed by a batch of human decisions"
date: 2026-10-29
author: agent
status: open
category: slow
severity: medium
task-type: ticket-preparation
cost: "Four review runs plus four decision rounds (time unmeasured)"
cause: suspected
fix-target: "plan review: apply accepted defaults, cap fresh-context rounds at two"
savings: "Unmeasured"
related:
  - "2026-10-29-jira-rejects-description-writes-over-32-767.md"
source: "adlc/SLOW-THINGS.md item 35"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 35, logged in the session "Prepare AIENG-13684 through refine, plan, and breakdown".

**Context.** Benjamin DeGrieck prepared Jira ticket AIENG-13684 through refine, plan, and breakdown over 2026-10-28 and 2026-10-29, using the ADLC commands with the Atlassian MCP (`plugin-atlassian-atlassian`) on the DataSense site. Windows 11, Cursor. Timings below were not measured; counts are from the session.

**Observed.**

- The plan went through four fresh-context divergence review rounds (`reviewing-divergence`), each followed by a batch of decisions put to the human. Many came with a recommended default, and the human accepted that default.
- Each round forced a plan revision (see item 33 for the write cost of each).
- Time cost: unmeasured. Four review subagent runs plus four decision rounds.

## Cause

**Suspected cause (unverified).** Findings of different weight went to the human in the same batch, and a later round re-reviewed text the earlier round had already settled. Not checked against the review reports.

## Fix

**Status in `SLOW-THINGS.md`.** Open, fix proposed

**Process change.** Not applied.

- In `reviewing-divergence`, ask for a gate recommendation per finding, and state in the report which findings have a recommended default.
- In `/adlc-plan`, apply accepted-default findings without asking, and ask the human only about findings with no default or with a cost or scope impact.
- Cap fresh-context rounds at two. Round three onward checks only the text changed since the previous round.

**World-class solution.** Not researched.

**Expected savings.** Unmeasured. If the two rules hold, about two of the four rounds and most of the default-accepting decision batches would not happen. Hits once per plan.
