# ADR-0002: Vendor upstream skills verbatim with provenance pins

## Status

Proposed

## Date

2026-12-14

## Context

Kyber is built mostly from other people's work: pstack's poteto-mode router and playbooks, and Matt Pocock's skills. It has to replace the pstack marketplace plugin (same-named skills load twice if both are installed) while still picking up upstream fixes.

## Decision

Kyber copies upstream skills and playbooks into its own plugin verbatim, pinned to a full upstream commit: pstack `cursor/plugins@69cc683` and `mattpocock/skills@26fa27a` to start. Every vendored item records its origin, upstream repo, path and commit in frontmatter, and the MIT notices ship in `licenses/`. Vendored text is not edited; local behavior comes from extension skills (ADR-0001), and unwanted items are switched off through `disabled.skills` and `disabled.playbooks` rather than deleted, so upstream refreshes stay clean diffs.

## Considered Options

- **Install pstack from the marketplace alongside Kyber.** Rejected: Cursor loads both copies of a same-named skill.
- **Fork and edit upstream text freely.** Rejected: every refresh becomes a manual merge, and it's no longer clear which lines are upstream's.

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md`
