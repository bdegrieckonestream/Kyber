---
title: "Make the phase container configurable: Sub-task, Story, or none"
date: 2026-10-29
author: bdegrieck
status: open
category: friction
severity: high
task-type: ticket-preparation
related:
  - "2026-10-29-f-003-sub-task-creation-failure-surfaces-only.md"
  - "2026-10-29-jira-sub-task-creation-refused-with-missing.md"
source: "adlc/FEEDBACK.md F-007"
---

## What happened

From Ben's ADLC `FEEDBACK.md`, F-007, recorded while preparing AIENG-13684 through refine, plan and breakdown. One ticket took many human questions across the three stages. The entries below come from that single session.

**Affects.** `/adlc-breakdown`, `breakdown-planning`, `adlc-jira-operations`, `execution-orchestration`, `ticket-preparer` agent

The human's Jira management bans Sub-task issues and the team uses Stories only, but ADLC assumes phases are Jira Sub-tasks (breakdown creates them, execution-orchestration finds them by `parentId`, `ticket-preparer` stops after producing them). Breakdown failed late with "Missing Team", and the phases had to be put into the parent description and a hand-copied file instead. This supersedes F-003, which only proposed a preflight of Sub-task creation.

## What was wanted

Make the phase container a repo setting, for example `jira.phase_issue_type: Sub-task | Story | none` in the repo's ADLC config, with `Sub-task` as the default so current repos behave as before.
- `Story`: breakdown creates one Story per phase and links it to the parent with an issue link (for example "is part of"), with Blocks links between phases for ordering.
- `none`: phases stay as a `## Breakdown` section in the parent description, with no child issues created.
- `/adlc-breakdown` reads the setting first. If it is unset, or the chosen type is not creatable, it asks once at the start and offers to save the answer, rather than failing after drafting. Required fields (such as Team) are checked in that same preflight.
- `adlc-jira-operations` gets the link-based create and list operations alongside the Sub-task ones.
- `execution-orchestration` finds phases through issue links in `Story` mode and by parsing the Breakdown section in `none` mode, not by `parentId`.
- `ticket-preparer` asks for the phase container once at the start of a ticket, before refine, and passes it through to breakdown and execute.

**Effort to benefit (guess).** Medium effort / High benefit
