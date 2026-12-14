# Kyber Phase Plan

**Date:** 2026-12-11
**Goal:** Settle what Ben expects from Kyber, then the phase plan for phases 2 to 10.

## Context

Kyber is a Cursor plugin that gives agent work one front door: `/kyber <task>` routes to a playbook, copies its steps into the todo list, runs them, and proves the result. pstack's poteto-mode is the backbone; Matt Pocock, onestream-developer, and Ben's personal skills plug into playbook steps.

The original grill transcript, design doc, and build plan that PR #1 and PR #2 cite ("design section 2", "design section 8", phases 0 to 10) haven't been found. This session rebuilds the design from what's already settled and produces the phase plan as the new source of truth.

Prior work:

- [kyber PR #1](https://github.com/bdegrieckonestream/kyber/pull/1): Phase 0, scaffold at 0.1.0 (merged; `main` = `f5c8dbc`).
- [kyber PR #2](https://github.com/bdegrieckonestream/kyber/pull/2): Phase 1, version tooling and CI gates at 0.1.1 (open).
- [ben-datasense-workflows PR #38](https://github.com/bdegrieckonestream/ben-datasense-workflows/pull/38): skills comparison brainstorm (pstack, Matt Pocock, onestream-developer, Ben's skills), the input that led to Kyber (draft).

## Artifacts

| File | Type | Summary |
|------|------|---------|
| brainstorming/0001-grill-kyber-phase-plan.md | Brainstorming | Grill: questions, answers, settled decisions |
| [../../adr/](../../adr/index.md) | ADRs | ADR-0001 to ADR-0005 (Proposed), promoted from the grill |

Glossary: [Domain terms in `AGENTS.md`](../../../AGENTS.md#domain-terms).

## Outcome

Thirteen rounds settled 75 decisions. The grill doc is now the source of truth for Kyber's design and phase plan.

**What Ben expects from Kyber.** Kyber is for Ben first. Its value is a consistent process with proof at the end, not more skills. Day one covers four task types: bug fix, small feature or ticket, code review, and PR. Check-ins start at `moderate` and loosen only on feedback evidence. It behaves the same in local Cursor and cloud agents. It never merges, never pushes to main, and never writes outside the repo without a checkpoint.

**Feedback and usage.** Feedback follows shift left and uses fixed categories. Ben and agents both write entries, and agents self-report on judgment, not timers. Usage is one line per run. Both live in the Kyber repo. The retro turns entries into one PR that Ben approves, keeps a bottleneck report, and tags unused skills as deprecated.

**Skills.** Upstream wins where skills overlap. Kyber vendors pstack and Matt's skills verbatim at pinned commits. Every customization, team or personal, is an extension skill that the router picks (personal over team over base). Language and style rules belong in each repo, not in Kyber. `sk-jira-ticket`, `sk-b-understand` and `sk-b-stack` are deprecated, and pstack `typescript-best-practices` and the autopilot playbooks are disabled. There is one build playbook, based on `implement-spec`, with independent verification, divergence review, and a decision trail.

**Phase plan.** P0 scaffold (done), then:

- P1: CI gates.
- P2: vendor pstack.
- P3: router.
- P4: run record and feedback.
- P5: vendor Matt's skills plus team extensions.
- P6: day-one playbooks.
- P7: retro.
- P8: build playbook.
- P9: helpers and keepers.
- P10: cutover and 1.0.0.

P2 and P5 can run in parallel, and P6 to P9 can run in parallel after P4. Each phase is one draft PR that Ben merges. From P6 on, a phase's exit proof includes a real `/kyber` run.

**Promoted.** Five ADRs, all Proposed (see the [ADR index](../../adr/index.md)):

- [ADR-0001](../../adr/0001-extension-skills-only-customization.md): extension skills.
- [ADR-0002](../../adr/0002-vendor-upstream-verbatim-with-pins.md): vendor verbatim with pins.
- [ADR-0003](../../adr/0003-feedback-and-usage-in-kyber-repo.md): feedback and usage in the repo.
- [ADR-0004](../../adr/0004-repo-rules-first.md): repo rules first.
- [ADR-0005](../../adr/0005-one-build-playbook-on-implement-spec.md): one build playbook.

Two candidates weren't promoted: autonomy loosening on evidence, and Kyber as the single home. The glossary in [`AGENTS.md`](../../../AGENTS.md#domain-terms) has 19 terms, grouped as running work, feedback, and skills.

**What remains.**

- The design is settled; nothing is open. Ben moves the ADRs from Proposed to Accepted.
- Follow-ups outside this session:
  - Land kyber PR #2.
  - onestream-developer PR #62 has to land before Kyber switches to `core-jira-ticket`.
  - The ben-datasense-workflows PR that empties `sk-b-stack`.
  - Merging brainstorm PR #38.
- The code doesn't reflect two decisions yet. They are the P3 router's job:
  - `config/defaults.json` still ships `checkins: heavy`.
  - The README describes the old check-in behavior.
