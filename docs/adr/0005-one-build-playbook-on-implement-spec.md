# ADR-0005: One build playbook, based on `implement-spec`

## Status

Proposed

## Date

2026-12-14

## Context

Two vendored items build multi-ticket work. pstack's `autopilot-stack` (via `autopilot-full`) ships a queue of separate changes, one cloud owner and one ready PR each, with strong independent verification. Matt's `implement-spec`, as Ben adapted it, builds one spec's ticket graph onto an integration branch per repo, through local-worktree or cloud workers, with draft PRs and a ledger, but only static review. Shipping both gives the router two overlapping choices, and each lacks what the other has.

## Decision

Kyber has one build playbook. `implement-spec` is the base, with its upstream text untouched. Extension skills (ADR-0001) add, from pstack: an independent verification step after the fix pass, run by agents that wrote none of the code (`os-test-ui` or the repo's `verify-*` skill for the live check); a decision trail next to the ledger; and a PR-shape choice of integration, stacked, or one draft PR per independent ticket. The last shape covers `autopilot-stack`'s job, since a queue is a ticket set with no blocking edges. `autopilot-stack` and `autopilot-full` stay vendored but are listed in `disabled.playbooks`.

## Considered Options

- **Keep both playbooks.** Rejected: two routes for one job, with draft-PR and verification rules to keep in sync across both.
- **Use `autopilot-stack` as the base.** Rejected: it doesn't read a ticket graph, runs only in the cloud, and opens ready PRs, so rebuilding Ben's inputs, local Docker worktrees, cross-repo order and draft rule there is the bigger job.

## Consequences

Ready PRs and owners force-pushing their own PRs stay out of Kyber.

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md`
