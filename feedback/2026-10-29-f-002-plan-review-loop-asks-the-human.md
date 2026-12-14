---
title: "Plan review loop asks the human about defaults they always accept"
date: 2026-10-29
author: bdegrieck
status: open
category: friction
severity: high
task-type: ticket-preparation
related:
  - "2026-10-29-f-001-refine-asks-one-question-round-per.md"
  - "2026-10-29-f-006-add-a-light-mode-to-ticket.md"
  - "2026-10-29-four-fresh-context-plan-review-rounds-each.md"
source: "adlc/FEEDBACK.md F-002"
---

## What happened

From Ben's ADLC `FEEDBACK.md`, F-002, recorded while preparing AIENG-13684 through refine, plan and breakdown. One ticket took many human questions across the three stages. The entries below come from that single session.

**Affects.** `/adlc-plan`, `reviewing-divergence`

Plan ran four fresh-context review rounds. Each ended in a batch of decisions for the human, several with a recommended default, and the human accepted every default.

## What was wanted

Auto-apply findings that have a recommended default and are not requirement changes, and list them in the report. Ask only about real trade-offs. Cap review at two rounds unless a blocker remains.

**Effort to benefit (guess).** Medium effort / High benefit
