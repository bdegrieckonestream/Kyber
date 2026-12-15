# ADLC Requirements

**Date:** 2026-12-15
**Goal:** Decide which ideas from the ADLC comparison Kyber adopts next, where they live, and what they must never do.

## Context

A comparison of OneStream's ADLC plugin and HG Capital's ADLC with Kyber 0.14.0 found nine ideas worth adopting. This session grilled which to take now. The comparison itself isn't in this repo; the grill doc summarizes it under "Input".

Prior work: [phase-plan session](../2026-12-11-kyber-phase-plan/index.md), whose decision 74 (no PR babysitter) this session amends.

## Artifacts

| File | Type | Summary |
|------|------|---------|
| brainstorming/0001-grill-adlc-requirements.md | Brainstorming | Grill: questions, answers, settled decisions |
| designs/0001-requirements-adlc-ideas.md | Requirements | Four requirements with acceptance criteria, order of work, open questions |
| [../../adr/](../../adr/index.md) | ADRs | ADR-0007 and ADR-0008 (Proposed), promoted from the grill |

Glossary: [Domain terms in `AGENTS.md`](../../../AGENTS.md#domain-terms).

## Outcome

Three of nine ideas are taken, plus one added requirement. Six decisions settled.

- **Independent expected values** in `implement-spec` verify: expected results come from a direct query, a hand-worked case or the spec's example, never the test writer's fakes; with none reachable the result is `unverified`.
- **Four review lenses** (rules, wiring, edges, deletion) in the `code-review` extension, and every finding labeled local fix or design signal.
- **`drive-to-green`**, an opt-in skill that fails closed: UNKNOWN, not 0; CI only on drafts; auto-fix only typos, lint and clear bugs; never merge. `open-pr` stays no-babysit by default.
- **Post-PR tools readiness** in setup: reports `gh auth status`, CircleCI MCP or the `gh pr checks` fallback, and `GH_TOKEN` on cloud; stores no secrets and never blocks.

The tracker stays read-only in the base, ideas are rewritten in Kyber's own words, and requirements live here with decisions promoted to ADRs. The stop-gate and merge-guard hook and the sizing hint are deferred.

**Promoted.** Two ADRs, both Proposed (see the [ADR index](../../adr/index.md)):

- [ADR-0007](../../adr/0007-opt-in-fail-closed-drive-to-green.md): opt-in, fail-closed `drive-to-green`.
- [ADR-0008](../../adr/0008-post-pr-tools-readiness-is-reported-never-stored.md): readiness is reported, secrets never stored.

## What remains

- A person moves ADR-0007 and ADR-0008 from Proposed to Accepted.
- Open before the implementation spec (details in the requirements doc):
  - Name CircleCI in the base, or add a `ci-status` slot.
  - What `drive-to-green` does with review threads on a non-draft PR (proposed: report only).
  - The fix-round cap (proposed: three) and whether `GITHUB_TOKEN` counts as `GH_TOKEN`.
- No code has changed. Implementation is four small PRs, in this order: verify text, review lenses, readiness check, `drive-to-green`.
