---
name: domain-modeling
description: "Kyber team extension of the domain-modeling skill: the glossary lives in the repo's glossary doc or an AGENTS.md Domain terms section, decisions settle in docs/worklog first, ADRs are promoted from the worklog in the team format, and stable docs never link into the worklog. The router loads it in place of domain-modeling; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: domain-modeling
---

Use the `domain-modeling` skill ([skills/domain-modeling/SKILL.md](../../../skills/domain-modeling/SKILL.md)) unchanged: challenge terms, sharpen fuzzy language, test with scenarios, and cross-check the code. Then apply the rules below. Where they differ from `domain-modeling` or its `GLOSSARY-FORMAT.md` and `ADR-FORMAT.md`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, an existing `docs/adr/template.md`); where the repo says otherwise, the repo wins, and say so.

The worklog, ADR and linking rules come from onestream-developer's worklog and ADR conventions. `grill-with-docs`'s extension relies on them, so they live once, here.

## File structure

```
/
├── AGENTS.md                         ← "Domain terms" section, only if there's no glossary
├── docs/
│   ├── concepts/glossary.md          ← or docs/overviews/glossary.md
│   ├── adr/
│   │   ├── index.md
│   │   ├── template.md               ← optional; used when present
│   │   └── 0001-event-sourced-orders.md
│   └── worklog/
│       └── 2026-06-19-order-cancellation/
│           ├── index.md
│           └── brainstorming/0001-grill-order-cancellation.md
└── src/
```

Read "the glossary" wherever `domain-modeling` says `GLOSSARY.md`.

## Glossary

Pick the first that applies:

1. An existing `docs/concepts/glossary.md` or `docs/overviews/glossary.md` (in a monorepo, the one in the package the topic belongs to). Add to it.
2. No glossary: add or extend a short `## Domain terms` section in the nearest `AGENTS.md` for that code area. Use the same term entries as `GLOSSARY-FORMAT.md`, without its title and description.

Never create a root `GLOSSARY.md` or a `GLOSSARY-MAP.md`. When more than one glossary could fit, infer which one the topic relates to. If unclear, ask.

On top of `GLOSSARY-FORMAT.md`'s rules:

- **No implementation details.** No class names, file paths, or how the code does it.
- **No worklog links.** The glossary is a stable doc; it never links into `docs/worklog/`.

## Worklog

Each session lives in `docs/worklog/<YYYY-MM-DD>-<topic>/` (today's date, lowercase hyphenated topic) with an `index.md`. Use `packages/<pkg>/docs/worklog/` instead when the work is scoped to one package that has its own `docs/`. Decisions settle here first.

When a decision settles, write it into the session's worklog doc (for a grill, `brainstorming/XXXX-grill-<topic>.md`). If no session folder exists yet, create it and its `index.md` first:

```md
# {Topic Title}

**Date:** {YYYY-MM-DD}
**Goal:** {One sentence: what this session aims to settle.}

## Context

{Why this is happening; links to issues, prior work, or stable docs.}

## Artifacts

| File | Type | Summary |
|------|------|---------|

## Outcome

{Filled in at the end: what was decided, what was promoted, what remains.}
```

Add a row to the Artifacts table for every file the session adds to the folder. Number files inside each subfolder (`brainstorming/`, `designs/`) as `XXXX-<kind>-<topic>.md`, one more than the highest number already there, starting at `0001` and never reusing a number.

## ADRs

An ADR is only ever a promotion of a decision already settled in the worklog. Offer one only after the user confirms you've reached a shared understanding, and only when it passes `ADR-FORMAT.md`'s three-part bar. If it fails the bar, the worklog entry is enough.

If `docs/adr/template.md` exists, use it. Otherwise use this template instead of `ADR-FORMAT.md`'s one-paragraph form:

```md
# ADR-NNNN: {Short title of the decision}

## Status

Proposed

## Date

YYYY-MM-DD

## Context

{1-3 sentences: what forced the decision.}

## Decision

{What we decided, and why.}

## Design Source

`docs/worklog/YYYY-MM-DD-topic/brainstorming/XXXX-grill-topic.md`
```

- A new ADR starts as **Proposed**; the user moves it to Accepted.
- `ADR-FORMAT.md`'s optional sections still apply (Considered Options, Consequences), plus **Related ADRs** when it builds on or supersedes another ADR.
- **Index.** After adding an ADR or changing its status, update `docs/adr/index.md` (create it with the first ADR):

  ```md
  # Architecture Decision Records

  | # | Title | Status | Date | Summary |
  |---|-------|--------|------|---------|
  | [0001](0001-event-sourced-orders.md) | Event-sourced orders | Proposed | 2026-06-19 | Write model is an event log |
  ```

- **When a decision changes**, don't rewrite or delete an accepted ADR. Write a new ADR for the new decision, list the old approach in its Considered Options, set the old ADR's status to `Superseded by ADR-NNNN`, and update the index. This replaces `ADR-FORMAT.md`'s "delete the old ADR".

## Linking

Stable docs (ADRs, the glossary) never link into `docs/worklog/`. The only allowed cite is an ADR's Design Source field, as a backtick path, never a markdown link. Context, Decision, and Related ADRs never reference `docs/worklog/`. Worklog docs may link to stable docs freely.
