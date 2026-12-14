# ADR-0004: Repo rules first; Kyber ships no language or style skills

## Status

Proposed

## Date

2026-12-14

## Context

pstack ships a TypeScript best-practices skill, and Ben had a personal coding-preferences skill. Checked against synapse, the pstack skill disagreed with the repo's own lint and rules in several places, and the personal skill held rules the repos don't. A Kyber skill that restates or contradicts a repo's standards gives agents two sources of truth.

## Decision

Each repo's lint configuration and rules files (`AGENTS.md`, `.cursor/rules`) are the source of truth for language and style. Kyber ships no language or style skills: pstack `typescript-best-practices` is disabled, and Ben's coding-preferences skill is emptied. When a rule is missing, the fix is a new lint rule or rules-file change in that repo, not a Kyber skill. A person's own preferences may still exist as extension skills (ADR-0001), but the agent checks the repo's rules first, and the repo wins.

## Considered Options

- **Keep pstack's TypeScript skill plus a per-repo extension listing the conflicts.** Rejected: it keeps a second standard alive and has to be maintained against every repo change.
- **Move the personal skill's leftover rules into the repo.** Rejected for now: the repos are expected to cover what matters, and anything missing will surface through feedback.

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md`
