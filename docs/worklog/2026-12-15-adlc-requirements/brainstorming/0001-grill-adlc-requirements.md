# Grill: ADLC Requirements

**Status:** Complete
**Created:** 2026-12-15
**Goal:** Decide which ideas from the ADLC comparison Kyber adopts next, where they live, and what they must never do.
**Input:** the "ADLC vs Kyber" comparison, summarized under [Input](#input) (compared at Kyber `main`, 0.14.0, `5e6e590`).
**Changelog:**
- 2026-12-15: Grilled the comparison's ideas 1 to 9 and its three open questions; settled decisions 1 to 5
- 2026-12-15: Added the "post-PR tools" readiness check as a requirement; settled decision 6
- 2026-12-15: Requirements written and two ADRs proposed; session closed (status Complete)

> **How this record was made.** The decisions below are the user's, as given at the end of the grill. The questions are reconstructed from the comparison's idea table and its "Open questions" list, so each decision sits under the question it answers. Each answer is the user's decision as stated; nothing here was decided by the agent.

---

## Input

The comparison of two plugins named ADLC with Kyber, written against Kyber 0.14.0: OneStream's `core-adlc` and HG Capital's ADLC (Cursor port, no license found in its repo). Its bottom line: ADLC is stronger at the build-and-verify middle, at deterministic hooks, and at life after the PR opens; Kyber is stronger at layering, check-in control, cloud portability and closing its own feedback loop. It listed nine ideas ordered by value for effort, and three open questions.

The nine ideas, in the comparison's order:

1. Independent expected values in verify.
2. Review lenses and finding triage in `code-review`.
3. An opt-in drive-to-green skill.
4. An optional stop gate and merge guard hook.
5. A sizing hint at the requirements checkpoint.
6. A premise and rule check in the requirements draft.
7. A run signature (`Kyber-Run:` trailer).
8. Worker-run hygiene.
9. A cost lever.

The three open questions: should "never merge, never push to default" earn a runtime guard; is the babysit line in `open-pr` a principle or a defer; is there a OneStream ADLC consumer Kyber should interoperate with.

## Questions and answers

### Round 1 (scope and placement)

**Q1 - Scope**: Which of the nine ideas does this session take?
_Recommended_: Ideas 1 to 3 only. They are the highest value for the least change, and none needs a new mechanism in the router.
_Answer_: Ideas 1 to 3 only. Idea 4 (the stop-gate and merge-guard hook) and idea 5 (the sizing hint) are deferred. Ideas 6 to 9 are not taken up.

**Q2 - Idea 1 placement**: Where do independent expected values go?
_Recommended_: `extensions/base/implement-spec/verify.md`, in the criteria and live lanes, with a "no data reachable: label it unverified" outcome.
_Answer_: Yes, in the implement-spec verify step.

**Q3 - Idea 2 placement**: Where do the review lenses go, and which?
_Recommended_: The `code-review` extension, with four lenses (rules, wiring, edges, deletion) and a local-fix versus design-signal label on every finding.
_Answer_: Yes, the `code-review` extension, those four lenses, with that triage.

**Q4 - Idea 3 shape**: How does post-PR follow-up ship, given grill decision 74 ("No PR babysitter for now") and the babysit line in `open-pr`?
_Recommended_: As an opt-in skill that no playbook calls, so `open-pr` stays no-babysit by default. The skill fails closed: UNKNOWN rather than 0 when a poll fails, CI only on draft PRs, auto-fix only typos, lint and clear bugs, and never merge.
_Answer_: Yes. A drive-to-green opt-in skill, `open-pr` unchanged by default, fail closed as described.

**Q5 - Idea 4**: The first open question asks whether the hard limits earn a runtime guard.
_Recommended_: Defer it. Plugin hooks don't run on managed Cloud Agents, so a guard covers only local runs, and the three ideas above need no hook.
_Answer_: Deferred. The stop-gate and merge-guard hook is not part of this work, and the limits stay prose for now.

### Round 2 (boundaries)

**Q6 - Tracker writes**: Does drive-to-green, or anything else here, write to the ticket tracker (status moves, comments)?
_Recommended_: No. The tracker stays read-only in the base; ticket writes happen only through a team layer's slots (`ticket-batch`), behind a checkpoint, as ADR-0006 and grill decisions 8 and 70 already say.
_Answer_: Yes. Read-only in the base; writes only through team-layer slots.

**Q7 - Borrowing**: How do we take ideas from the two ADLC plugins?
_Recommended_: Take the ideas only and rewrite them in Kyber's own words. Copy no text. (Grill decision 70 already left out vendoring HG ADLC files because it has no license.)
_Answer_: Ideas only, rewritten in Kyber's own words. The user sees no licensing concern.

**Q8 - Where requirements live**: Where do these requirements and their decisions go?
_Recommended_: Requirements in this worklog session. A decision becomes an ADR only when it is hard to reverse, surprising without context and a real trade-off.
_Answer_: Yes. Requirements live in the worklog; decisions are promoted to ADRs.

### Round 3 (added requirement)

**Q9 - Does drive-to-green work on a cloud VM and on a machine with no CI tool set up?**
_Recommended_: Add a setup check, "post-PR tools", that only reports: whether `gh` is signed in, whether the CircleCI MCP server is connected (else CI status falls back to `gh pr checks`), and, on a cloud VM, whether `GH_TOKEN` is set. It never stores a secret and never blocks setup.
_Answer_: Added as a requirement, as recommended.

## Settled decisions

1. **Scope is ideas 1 to 3.** This work takes three ideas from the comparison: independent expected values in `implement-spec` verify; four review lenses (rules, wiring, edges, deletion) with local-fix versus design-signal triage in the `code-review` extension; and an opt-in drive-to-green skill that fails closed (UNKNOWN, not 0; CI only on drafts; auto-fix only typos, lint and clear bugs; never merge). The stop-gate and merge-guard hook (idea 4) and the sizing hint (idea 5) are deferred. Ideas 6 to 9 are not taken up. (Q1 to Q5)
2. **Drive-to-green is opt-in; `open-pr` stays no-babysit by default.** No playbook calls the skill; it runs only when asked. This amends grill decision 74 of the phase-plan session ("No PR babysitter for now"): the skill now exists, but only on request. (Q4)
3. **The tracker stays read-only in the base.** Ticket writes happen only through a team layer's slots. Drive-to-green never moves a ticket's status. (Q6)
4. **Ideas only, in Kyber's own words.** No ADLC text is copied; the user sees no licensing concern. (Q7)
5. **Requirements live in the worklog; decisions are promoted to ADRs.** The requirements are in [`designs/0001-requirements-adlc-ideas.md`](../designs/0001-requirements-adlc-ideas.md). Two decisions are proposed as ADRs (see below). (Q8)
6. **A "post-PR tools" readiness check in setup, report only.** It reports `gh auth status`, whether the CircleCI MCP server is connected (else the fallback is `gh pr checks`), and on a cloud VM whether `GH_TOKEN` is set. It never stores a secret and never blocks setup. (Q9)

## ADRs

Two of the six decisions meet all three tests (hard to reverse, surprising without context, a real trade-off). Drafted with status **Proposed**:

| Candidate | ADR | Decisions |
|-----------|-----|-----------|
| Post-PR follow-up is an opt-in, fail-closed skill, not a playbook step | [ADR-0007](../../../adr/0007-opt-in-fail-closed-drive-to-green.md) | 1 (idea 3), 2, 3 |
| Setup reports post-PR tool readiness and never stores secrets | [ADR-0008](../../../adr/0008-post-pr-tools-readiness-is-reported-never-stored.md) | 6 |

Not promoted: decision 1's two other ideas (the verify text and the review lenses are text changes a later PR can reverse), the tracker rule (already recorded by ADR-0006 and grill decisions 8 and 70), the "ideas only" rule (grill decision 70 covers it), and the worklog-versus-ADR rule (it follows the existing convention).

## Open

Carried into the implementation spec, none of them blocks the requirements:

- **CircleCI in the base.** ADR-0006 keeps team content out of the base, and the readiness check names the CircleCI MCP server. A `ci-status` slot would keep the base generic. See the requirements doc, open question 1.
- **Review threads on a non-draft PR.** "CI only on drafts" says nothing about ready PRs. The requirements propose report-only. See open question 2.
- **The OneStream ADLC interoperability question** (the `ADLC-Run` trailer, Azure usage) was not grilled. It belongs with idea 7 (run signature), which is not taken up.
