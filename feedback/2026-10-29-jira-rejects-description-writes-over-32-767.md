---
title: "Jira rejects description writes over 32,767 characters, and every plan revision paid for it"
date: 2026-10-29
author: agent
status: open
category: bottleneck
severity: medium
task-type: ticket-preparation
cost: "2, 3, 3, and 6 write attempts per plan revision; 4 rejected breakdown appends (time unmeasured)"
cause: measured
fix-target: "Jira writes: count characters before writing"
savings: "An estimate: about 10 avoided failed writes across this ticket, about 1 to 2 turns each"
source: "adlc/SLOW-THINGS.md item 33"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 33, logged in the session "Prepare AIENG-13684 through refine, plan, and breakdown".

**Context.** Benjamin DeGrieck prepared Jira ticket AIENG-13684 through refine, plan, and breakdown over 2026-10-28 and 2026-10-29, using the ADLC commands with the Atlassian MCP (`plugin-atlassian-atlassian`) on the DataSense site. Windows 11, Cursor. Timings below were not measured; counts are from the session.

**Observed.**

- The ticket description (specification, plan, and breakdown together) is about 31k characters, at the Jira limit. Writes failed with `CONTENT_LIMIT_EXCEEDED`.
- Plan revisions took 2, 3, 3, and 6 write attempts. Each attempt re-sent the whole description and then trimmed text by hand.
- The Breakdown section could not be appended at all (four rejected attempts) until old story text was trimmed.
- Time cost: unmeasured. Each rejected attempt is a full description-sized tool call plus a turn to cut text.

## Cause

**Cause (measured).** Jira Cloud caps description and comment text at 32,767 characters and cannot be configured. The error says only `CONTENT_LIMIT_EXCEEDED`, not the size or by how much. `adlc-jira-operations`, `technical-planning`, and `breakdown-planning` keep the specification, plan, and breakdown in one description and do not check its length before writing.

## Fix

**Status in `SLOW-THINGS.md`.** Open, fix proposed

**Process change.** Not applied.

- Before any description write, count the characters of the final text. If it is over about 30,000, do not send it.
- In `technical-planning` and `breakdown-planning`, keep the description for the specification and a short plan summary. Put the full plan and breakdown in Jira comments (also limited, so split at about 10,000 each) or an attachment, and link them from the description.
- In `adlc-jira-operations`, add the length check and the `CONTENT_LIMIT_EXCEEDED` meaning to the update-description recipe.

**World-class solution.** Treat the limit as a design constraint. Atlassian confirms Cloud cannot bypass the 32,767-character limit for descriptions and comments, and its own workarounds are to split the text or move it into an attachment ([Atlassian KB on the limit](https://support.atlassian.com/atlassian-cloud/kb/commentbodycharacterlimitexceededexception-no-message-or-the-entered-text-is-too-long-it-exceeds-the-allowed-limit-of-32-767-characters-error-message-in-jcma/)). The raising of the limit is an open suggestion ([JRACLOUD-59124](https://jira.atlassian.com/browse/JRACLOUD-59124)), so do not plan around it.

**Expected savings.** An estimate: about 10 avoided failed writes across this ticket, about 1 to 2 turns each. Hits once per large ticket.
