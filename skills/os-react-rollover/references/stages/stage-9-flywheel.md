# Stage 9: Flywheel

**0001:** Stage 10; P10 (incidents and lessons), P7 8.8 (promotion to lint), P3 9.14 (vocabulary and policy tuning). **Readiness:** draft-able with known gaps (where the lessons and incident logs live is open, OQ-24 and OQ-25).

## Purpose

Make the next rollover cheaper: turn what went wrong into rules the agent receives next time, and send tooling gaps to the people who own the tools.

## Inputs

`run/incidents.yaml`, `run/decisions.md` (overturned decisions by match status), `verifications/.../01-conventions.md` (findings per rule, waivers), `evidence/legacy/ledger.md`, the pilot metrics in `rollover-state.yaml` `log`.

## Procedure

1. **Incidents complete:** every user correction, changed provisional decision, exception stop, and extra CI round has an `IN-n` entry (0001 P10 shape).
2. **Draft lessons** (`run/lessons.yaml`, `LL-n`): one instruction per recurring or costly mistake, tagged with the stages, artifacts, and archetypes it applies to. The user confirms each lesson's wording; unconfirmed lessons stay `confirmed_by: null`.
3. **Propose promotions:** a lesson that maps to a lint rule, a mapping row, a P5 catalog entry, or a Synapse rule file is proposed to its owner (P7 8.8). A review finding seen on two rollovers is a lint candidate.
4. **Tune the policy:** a P3 match status whose logged decisions were overturned more than once moves to `ask` in the next rollover's `decision-policy.yaml`; synonyms the matcher missed join the table.
5. **Tooling rows:** Lens gaps from `evidence/legacy/ledger.md` become candidate rows for the P1 tooling ledger; gaps in this skill go in the packet's `feedback.md` ("From the user", then "Observed by the agent"; problem, proposed fix, where in the skill) as edits proposed to the user. When they are folded into the skill, each item is annotated with where it landed (run 02 did this without a Stage 9 run).
6. **Metrics row:** interventions per stage, lessons and repeats, time to PR, rounds to clean, findings per rule, waivers, tokens if known (0001 Section 15.2).

## Outputs

`run/incidents.yaml` (complete), `run/lessons.yaml`, a metrics row in the packet `index.md`, proposed ledger rows and promotions listed for the user.

## Gate

None. Edits to documents other agents own (the P1 ledger, Synapse rules, this skill) are proposed, not made, unless the user approves them.

## Gaps logged

- **No durable home** for lessons and the cross-rollover incident index (OQ-24). They stay in the packet until one is chosen; the next rollover reads the previous packet's `run/lessons.yaml` by hand.
