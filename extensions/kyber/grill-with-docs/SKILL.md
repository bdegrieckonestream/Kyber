---
name: grill-with-docs
description: "Kyber team extension of the grill-with-docs skill: the grill is recorded in a docs/worklog session as it goes, and settled terms and decisions are promoted to the glossary and ADRs by the team's rules. The router loads it in place of grill-with-docs; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: grill-with-docs
---

Use the `grill-with-docs` skill ([skills/grill-with-docs/SKILL.md](../../../skills/grill-with-docs/SKILL.md)) unchanged: it runs `grilling` and `domain-modeling`. Where it loads `domain-modeling`, use the Kyber team extension of it ([extensions/kyber/domain-modeling](../domain-modeling/SKILL.md)) instead; that extension owns the glossary, worklog, ADR and linking rules this skill relies on. Then apply the rules below. Where they differ from the base skills, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`); where the repo says otherwise, the repo wins, and say so.

## 1. Start the worklog

Before the first round, create the session folder `docs/worklog/<YYYY-MM-DD>-<topic>/` and its `index.md` as the `domain-modeling` extension describes, with this row in the Artifacts table:

```md
| brainstorming/XXXX-grill-{topic}.md | Brainstorming | Grill: questions, answers, settled decisions |
```

Create the grill doc right away as `brainstorming/XXXX-grill-<topic>.md`, where `XXXX` is one more than the highest number in `brainstorming/` (start at `0001`, never reuse a number):

```md
# Grill: {Topic Title}

**Status:** Draft
**Created:** {YYYY-MM-DDTHH:MM:SS}
**Changelog:**
- {YYYY-MM-DDTHH:MM:SS}: Initial draft

---

## Questions and answers

### Round 1

**Q1 - {title}**: {question}
_Recommended_: {your recommendation}
_Answer_: {the user's answer}

## Settled decisions

1. {Decision, one or two sentences, with the reason.}

## Open

- {Questions still on the frontier.}
```

## 2. Update as answers settle

After each round, write the questions and answers into the grill doc, move every decision the answers settle into **Settled decisions**, refresh **Open**, and add a changelog line. Don't batch rounds up.

Resolved terms go straight to the glossary, per the `domain-modeling` extension.

## 3. Promote decisions to ADRs

Only after the user confirms you've reached a shared understanding, go through **Settled decisions** and offer an ADR for each one that passes the bar. Draft the ones the user picks per the `domain-modeling` extension: next number, status **Proposed**, the grill doc as Design Source, and a new row in `docs/adr/index.md`.

## 4. Close the session

Set the grill doc's status to `Complete`, and fill in the `index.md` **Outcome** with what was decided, which ADRs and glossary terms were written, and what remains open.
