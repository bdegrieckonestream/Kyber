# ADR-0001: Extension skills are the only way to customize a vendored skill

## Status

Proposed; amended by [ADR-0006](0006-generic-base-with-team-and-personal-layers.md): extensions live in `~/.kyber/extensions/` (personal), in team layers, and in the plugin's `extensions/base/`, not in owner folders inside the plugin.

## Date

2026-12-14

## Context

Kyber vendors skills and playbooks from pstack and Matt Pocock, then needs team rules (draft PRs, the repo validator, Jira, doc review format, build adapters) and per-person preferences on top. Editing vendored text breaks clean upstream syncs, and loading a second same-triggered skill makes two skills fire for one job.

## Decision

Every customization is an extension skill, built the way Matt's `grill-with-docs` extends `grilling`: it names its base skill, tells the agent to use that skill unchanged, and adds rules that take precedence. Extensions live at `extensions/<owner>/<base-skill>/SKILL.md`, where owner is `kyber` for team-level extensions and a person's handle (for example `bdegrieck`) for personal ones.

Extensions never trigger on their own. The base skill keeps its trigger; when it fires, the router swaps in the most specific matching extension (personal over team over base), so only one skill loads per job. Before applying an extension's rules, the agent checks the repo's own rules; the repo wins, and the agent says so.

## Considered Options

- **`local-addendum.md` files next to vendored skills.** Dropped for a second mechanism alongside extensions; one mechanism covers team and personal cases.
- **One global personal rules file loaded by every playbook.** Dropped: every run pays to read rules unrelated to the job, and it doesn't scale to teammates.
- **Per-skill override files (`overrides/<person>/<skill>.md`).** Dropped in favor of composition, which the upstream repos already use and which keeps the base readable on its own.
- **Patching vendored text.** Kept only as a fallback when an extension can't express a change, at the cost of merge work on every upstream refresh.

## Consequences

The router must resolve extensions before loading a skill. Cross-cutting preferences live once, in the extension of the skill that owns the behavior (for example branch naming lives in the router's extension), and other skills call that skill rather than copying the rule.

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md`
