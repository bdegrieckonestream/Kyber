---
title: "Jira Sub-task creation refused with Missing Team, found only after the plan was finished"
date: 2026-10-29
author: agent
status: open
category: bottleneck
severity: medium
task-type: ticket-preparation
cost: "One stray Task, one round of questions, a hand-copy file (time unmeasured)"
cause: suspected
fix-target: "Jira breakdown: read the phase issue type before drafting phases"
savings: "An estimate: one stray ticket, one round of questions, and the hand-copy file per affected ticket"
related:
  - "2026-10-29-f-007-make-the-phase-container-configurable-sub.md"
source: "adlc/SLOW-THINGS.md item 34"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 34, logged in the session "Prepare AIENG-13684 through refine, plan, and breakdown".

**Context.** Benjamin DeGrieck prepared Jira ticket AIENG-13684 through refine, plan, and breakdown over 2026-10-28 and 2026-10-29, using the ADLC commands with the Atlassian MCP (`plugin-atlassian-atlassian`) on the DataSense site. Windows 11, Cursor. Timings below were not measured; counts are from the session.

**Observed.**

- Creating a Sub-task failed with "Missing Team", although creating a top-level Task with Team set worked in the same session.
- The failure was found at breakdown, after the plan was finished. By then a stray Task (AIENG-26428) had been created while testing and had to be dealt with, and a round of questions to the user followed.
- The phases ended up in the description plus a hand-copy Sub-task file, instead of as Sub-tasks.
- Time cost: unmeasured. It cost one stray ticket, one round of user questions, and the manual hand-copy file.

## Cause

**Suspected cause (unverified).** On 2026-10-29 the human reported that their Jira management bans Sub-task issues entirely and the team uses Stories only. So the "Missing Team" refusal was most likely that policy surfacing as a misleading field error, not a Team field the call failed to fill. This is the human's report; the exact Jira rule (a work type scheme, a create restriction, or something else) was not inspected, and the Sub-task create-meta was not read. The earlier guess (a required Team field with a different name on Sub-tasks) is not ruled out. ADLC assumes phases are Jira Sub-tasks (`breakdown-planning` creates them, `execution-orchestration` finds them by `parentId`), so it never asked which issue type the repo uses for phases.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause unverified, fix proposed (`FEEDBACK.md` F-007)

**Process change.** Not applied.

- Before drafting phases, in `/adlc-breakdown` and in `ticket-preparer` before it starts the breakdown, find out the repo's phase issue type: read it from the repo's ADLC config if set, otherwise ask the human once, up front. Do not draft phases first and try to create them afterwards.
- The configurable phase container is proposed in `FEEDBACK.md` F-007 (`Sub-task`, `Story`, or `none`, with Sub-task as the default). That entry also moves the required-field check (such as Team) into the same preflight.
- Only if the chosen type is Sub-task, read its create-meta (`getJiraIssueTypeMetaWithFields`) to see whether it is creatable and which fields are required.
- Do not create a throwaway Task to probe. Use the config, a question, or the create-meta read instead.

**World-class solution.** Not researched. Deciding the container type before drafting is the cheaper fix; the create-meta endpoint is a read-only way to check whether a work type is creatable.

**Expected savings.** An estimate: one stray ticket, one round of questions, and the hand-copy file per affected ticket. Hits once per ticket in a repo or team that does not use Sub-tasks, until the phase container is configurable.
