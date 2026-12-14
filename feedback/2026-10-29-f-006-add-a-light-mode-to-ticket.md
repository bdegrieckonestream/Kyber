---
title: "Add a light mode to ticket-preparer that batches questions"
date: 2026-10-29
author: bdegrieck
status: open
category: friction
severity: high
task-type: ticket-preparation
related:
  - "2026-10-29-f-001-refine-asks-one-question-round-per.md"
  - "2026-10-29-f-002-plan-review-loop-asks-the-human.md"
source: "adlc/FEEDBACK.md F-006"
---

## What happened

From Ben's ADLC `FEEDBACK.md`, F-006, recorded while preparing AIENG-13684 through refine, plan and breakdown. One ticket took many human questions across the three stages. The entries below come from that single session.

**Affects.** `ticket-preparer` agent, `/adlc-prepare`

Preparing one ticket through refine, plan and breakdown asked the human open questions one at a time, many times over.

## What was wanted

Add a "light" mode that collects all open questions for a stage into one AskQuestion form per stage, instead of asking one at a time. Pairs with F-001 and F-002.

**Effort to benefit (guess).** Medium effort / High benefit
