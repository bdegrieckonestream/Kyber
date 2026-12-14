---
title: "Long specs and plans hit the Jira description size limit"
date: 2026-10-29
author: bdegrieck
status: open
category: friction
severity: high
task-type: ticket-preparation
related:
  - "2026-10-29-jira-rejects-description-writes-over-32-767.md"
source: "adlc/FEEDBACK.md F-004"
---

## What happened

From Ben's ADLC `FEEDBACK.md`, F-004, recorded while preparing AIENG-13684 through refine, plan and breakdown. One ticket took many human questions across the three stages. The entries below come from that single session.

**Affects.** `/adlc-plan`, `/adlc-breakdown`, `technical-planning`, `adlc-jira-operations`

Writes failed repeatedly with `CONTENT_LIMIT_EXCEEDED`. Plan revisions took 2 to 6 write attempts, and the Breakdown could not be appended without trimming old story text.

## What was wanted

Check description size before each write. Keep Specification and Technical Plan terse by default. For long sections, offer a Confluence page or a Jira comment instead of retrying the write.

**Effort to benefit (guess).** Medium effort / High benefit
