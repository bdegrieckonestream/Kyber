# Stage 4: Reconciliation into consolidated requirements

**0001:** Stage 3c, Stage 4 (council calibration), Gate 1; P3 Sections 9.1 to 9.14; DC-2, DC-11d. **Readiness:** draft-able with known gaps (ran once on Locations, delegated; `scripts/check_register.py` validates and renders the register; no matcher or synonym table, so pairing is by hand).

## Purpose

Merge the two blind requirement sets into one list of `R-*` that says what this dashboard must do, with acceptance criteria and a verification method for each, and make every difference visible: the agent decides and logs minor ones; the user decides requirement-defining ones. No legacy behavior is lost without a decision (the "accidentally lost" class, 0001 Section 9).

## Inputs

- `evidence/legacy/requirements.yaml` (with `surface-refs.yaml` for boundaries).
- `evidence/mock/requirements.yaml` and `clarifications.yaml` (MC answers, deferred MEDIUM entries, "pending design" entries).
- `contracts/needs.yaml` and `contracts/backend-readiness.md` (provisional).
- Stage 1 `lens-runs/` slot output, only to annotate state-carrying requirements with a candidate P5 role.

## Procedure

1. **Policy.** Copy P3 Section 9.6's `decision-policy.yaml` (product default) into `brainstorming/`. Only the user may add `overrides`; `always_ask: [drop, defer, result-change, new-url-parameter, new-ui-text]` is never relaxed (the last two are this skill's additions to P3's list, step 6).
2. **Key match** (deterministic): normalize keys through a synonym table seeded from the contract's resource names (`needs.yaml`), store it in the register's `synonyms`. Same normalized key and kind is a candidate pair.
3. **Semantic pairing:** read both requirements with their evidence; propose pairs (one-to-many allowed) with a reason and a confidence. Every item ends paired, unpaired, or uncertain.
4. **Relocation search:** for each unpaired LR, search the other screens of the mock (by `rg` on the export) for the behavior; for each unpaired MR, search other dashboards' legacy evidence if any exists. With no Atlas, a relocation has no receiver: `relocated-no-receiver`, an ask.
5. **Classify** each pairing and unpaired item (a [known shared surface](../navigation-and-surfaces.md#known-shared-surfaces) is a boundary: classify only how the page opens it, never its content) with one of P3's 15 match statuses (Match, Restyled, Reworked, Relocated, Mock gap, Mock removes, Contradiction, Ambiguous, New in mock, New in mock no backend, Promised not drawn, Legacy quirk, Derived, Platform, Uncovered). Use Stage 3's verdicts for "no backend". An LR and MR pair that differs in an input's accepted values (free text against a list, optional against required, a different length or range) is a `contradiction`, which is asked; never `reworked` or `restyled`. A Stage 2 entry left "pending Stage 4" is settled here the same way.
6. **Route** by the policy: ask, log, or record. **Always ask**, with drops, deferrals, and result changes: a new public URL parameter (a contract other pages and links will depend on) and new user-facing text that neither source quotes (run 03's skeptic caught both logged as agent decisions). Apply the three rules: requirement-defining wins (any option that removes, defers, or changes a result is asked); raise, never lower (low confidence or an `enforces`/`causes` surprise is raised to ask); cluster rule (three or more decisions on one view pointing at one entity or mock region become one cluster question).
7. **Platform checklist:** add `R-*` with origin `platform` for loading, empty, error, permission-denied, and deep link per view, where the sources did not already cover them.
8. **Uncovered items:** retry once to write the requirement; still uncovered is an ask ("is this a behavior?").
9. **Write the register** `brainstorming/requirements.yaml` (format below): every `R-*` with an EARS statement, Given/When/Then acceptance criteria (carry LR and MR `examples`), a verification method (test, demonstration, inspection, analysis), parity class, placement and need ids from Stage 3, and a candidate P5 role or event where state is involved. Precedence (DC-2): presentation and flow follow the mock; rules, guards, and side effects follow legacy until the user drops them. A field's accepted values, and what the server does with them, are rules and side effects: they follow legacy unless the user decides otherwise. The mock owns the control's look, label, and placement. **Quoted UI text is literal**: give a variable part a named placeholder (`"Deleted {name}."`) and spell out each plural form (`"{name} is mapped to 1 target"`, `"... {n} targets"`), never `"target(s)"`. The blind QA author asserts quoted text as written (Locations IN-3). At this stage every `status` is `Draft` (or `Baselined` once G4 passes); Stages 6 and 7 set the later ones.
10. **Loss Register:** Lost from legacy, Not built from mock, Relocated, Gained, each item with its decision. What the [Synapse UI standards](../synapse-ui-standards.md) cover is not a loss: a legacy grid's header Filters and column menu become the header filter popovers (Transform).
11. **Ask in one batch** (the card's [Where to answer](README.md#gate-card) list names each file and id), cluster cards first, each with legacy and mock statements, why it is asked, options, the agent's recommendation, and what it pauses. Use a structured question in the session. Quote each answer, with date and where it was given, into the decision entry. Keep working on requirements the asks cannot change. **Recommend the legacy behavior when the backend already supports it** (Stage 3 RC1 to RC3 Met). Recommend the mock's narrower option only when a quoted product decision asks for it. Never recommend accepting a loss whose follow-up is to restore the legacy behavior.
12. **Log everything else** in the register's `decisions` (P3 9.7 entry shape) and render them to `run/decisions.md`, riskiest first.
13. **Calibrate.** Run one fresh-context skeptic subagent in the ROLL role (0001 Section 12.1): it reads both source documents and the register, challenges every Lost-from-legacy item and every logged decision on an `enforces` or `causes` requirement, and may raise any logged decision to an ask. It is required in every run, delegated runs included; declining a council skips only the optional full council Debate (user decision), never this pass.
14. **Validate and render.** Run `python <skill>\scripts\check_register.py <packet> --stage 4`. It checks the fields and values below, statuses allowed at the stage, `derived_from` against both source files, every LR and MR cited by an `R-*` or a Loss Register item, needs against `contracts/needs.yaml`, decisions against `run/decisions.md`, (key, kind) uniqueness, plural shortcuts in quoted text, sign-off quotes, and open asks. It renders `brainstorming/0003-consolidated-requirements.md` from P3 Appendix C (banner while asks are open, sign-off block, summary counts, Loss Register, decisions needed, requirements by view, acceptance criteria, decision log, change log). Do not write the counts by hand: run 01's hand counts were wrong at first, and later went stale (parity Preserve 7 and Transform 21 against 8 and 20 in the register). Then check by hand what it cannot: P3 Appendix D (V1 to V15) items of judgment, and V16 and V17 in `../requirements-v0-format.md`. Put its result line on the G4 card.

## Delegated runs

A blanket delegation ("proceed without my approval") covers gates, not asks (DC-11d). It never answers an ask that drops, defers, or narrows a requirement, or changes its result. For each such ask:

- Flag it: record it as open in `run/decisions.md` and in `asks_open` in `rollover-state.yaml`, with the recommendation.
- Pause only the `R-*` it affects. They stay `Draft` and wait for the user; the rest go on.
- **Write how each paused `R-*` renders meanwhile**, as `interim:` next to its statement (which stays the recommended final behavior): the safest legacy-equivalent read-only view that implies no decision, a write action drawn disabled with a tooltip naming the ask, or a placeholder naming it. A mock-only write with no backend is not drawn. Stage 5's screen contract copies `interim`, so the register and the build agree; in run 02 they disagreed on five paused `R-*` until the blind QA author found it (D-65).
- Do not write a Loss Register acceptance on its behalf. A loss accepted only by delegation blocks G7.

Locations run 01 applied 17 asks as delegated defaults; one of them (A-2) accepted losing the legacy free-text address, which the backend already geocodes (address-field postmortem, 2026-10-14).

## Register format (`consolidated-requirements/v0`)

```yaml
schema: consolidated-requirements/v0
sources:
  legacy: { path: evidence/legacy/requirements.yaml, commit: <sha>, sha256: <hash> }
  mock:   { path: evidence/mock/requirements.yaml, commit: <sha>, sha256: <hash>, no_mock: false }
synonyms: [[feature-set, feature-source, data-source]]
requirements:
  - id: R-LIB-4                    # R-{VIEW}-{n}
    title: Delete selected generator instances
    view: library
    key: library.generator-instance.delete
    kind: causes
    statement: 'WHEN ... THE SYSTEM SHALL ...'
    origin: both                   # legacy | mock | both | platform | derived
    derived_from: [LR-LIB-12, MR-LIB-7]
    match_status: reworked
    parity: Transform              # Preserve | Transform | Drop | Add | Defer | Moved
    acceptance: [{ given: '...', when: '...', then: '...' }]
    verification_method: test      # test | demonstration | inspection | analysis
    placement: xperiflow           # react | synapse-server | xperiflow | dataflow
    needs: [BN-LIB-3]
    p5: { role: null, events: [E4, E5] }
    risk: null                     # set by the QA subagent in Stage 6
    status: Draft                  # Draft, or Baselined after G4; later statuses are listed under Tools
    interim: null                  # paused by an open ask: how it renders until the answer (Delegated runs)
    decisions: [D-LIB-2]
    evidence: [...]
loss_register: { lost_from_legacy: [], not_built_from_mock: [], relocated: [], gained: [] }
decisions: [ ... ]                 # P3 9.7 entries; ask entries quote the user
sign_offs: { baseline: null, loss_acceptance: [], completion: null }
```

## Outputs

`brainstorming/decision-policy.yaml`, `brainstorming/requirements.yaml`, `brainstorming/0003-consolidated-requirements.md`, `run/decisions.md`.

## Gate G4 (0001 Gate 1)

Gate card: asks (all answered), counts by origin, match status, route, and Loss Register section; plus every Gate 1 card from Stage 3, every P5 Unknown role and selection-versus-transient or preference call, every "pending design" MC to confirm, and every deferred MEDIUM clarification. Approving records **Baseline** (the list is complete; each `R-*` has acceptance criteria and a method) and **Loss acceptance** (each loss with release-note text). Blocked while any ask is open, any Uncovered item remains, or `check_register.py --stage 4` fails. In a delegated run an open ask blocks G4 only for the `R-*` it pauses ([Delegated runs](#delegated-runs)). Unreviewed logged decisions do not block G4; they block G7. On approval, set every `R-*` to `Baselined`.

## Tools

The Read tool on both requirement files and the register; `rg` on the mock export for relocation search; `scripts/check_register.py`; a fresh subagent for the ROLL pass; a structured question for asks.

**Statuses after Stage 4**, for reference: `Implemented` (Stage 6), `Verified` and `Accepted` (Stage 7), `Suspect` (an upstream change), `Waived` (a recorded waiver), `Superseded` (merged into another `R-*`, with `superseded_by`).

## Guardrails

- The agent never writes a sign-off without the user's quoted approval (P3 9.10).
- No agent decision may remove, defer, or change the result of a requirement (V13).
- An overturned decision later marks its `R-*` Suspect and sends the affected work back to the stage it fed.

## Gaps logged

- **Sign-off mechanism.** P3 records a sign-off as a PR approval on `requirements.yaml`. No PR exists at G4 and pushing needs approval. Chosen for v0: the user's in-session approval, quoted with date and session reference; replaced by the PR approval once the PR exists (Stage 8).
- **Council roster not adapted** (0001 follow-up 0011). Chosen: one ROLL skeptic pass by default; the `/discussion` council only if the user asks.
- **No product owner or mock owner yet** (P3-OQ-2). Loss acceptance is the developer's; the register records the missing roles.
- **P5 at reconciliation.** P5 9.9 attaches roles at 3c and decides Unknown roles at Gate 1, while the full State and Event Plan is generated at Stage 5. Chosen: candidate roles here, decided at G4; the plan in Stage 5, approved at G5.
