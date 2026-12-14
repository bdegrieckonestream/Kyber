---
name: core-designflow-juval-lowy-critic
description: "Kyber team extension of the core-designflow-juval-lowy-critic skill: the Lowy critic is opt-in and reviews DesignFlow artifacts only. Other designs, specs and diffs go to code-review or interrogate. Worklog placement follows Kyber's domain-modeling extension. The router loads it in place of core-designflow-juval-lowy-critic; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: core-designflow-juval-lowy-critic
---

The Lowy critic is an opt-in skill in Kyber. Decide first whether this task asked for it. Only when it did, use `core-designflow-juval-lowy-critic` ([skills/core-designflow-juval-lowy-critic/SKILL.md](../../../skills/core-designflow-juval-lowy-critic/SKILL.md)) unchanged, then apply the rules below. Where they differ from it, these rules take precedence. Before applying them, check the repo's own rules; where the repo says otherwise, the repo wins, and say so.

## When it runs

Run it only when one of these holds:

- Ben asks for it by name ("Lowy critic", "designflow review", or `/core-designflow-juval-lowy-critic`).
- The thing to review is a DesignFlow artifact: a file under `designflows/<name>/`.

Otherwise don't load it, even when a trigger such as "design critic" matched. Review a spec or plan with [`code-review`](../../../skills/code-review/SKILL.md)'s Spec axis or [`interrogate`](../../../skills/interrogate/SKILL.md), and a diff with `code-review`.

## Skills it names that Kyber doesn't ship

- `core-al-agents-worklog`: use the worklog rules in the Kyber team extension of `domain-modeling` ([extensions/kyber/domain-modeling](../domain-modeling/SKILL.md)) for naming and numbering. The critic's output folder, `designflows/<name>/worklog/{YYYY-MM-DD}-lowy-design-review/`, stays as the critic says.
- `core-al-socratic-partner`, `core-al-verification-create-analysis`, `core-al-implementation-skeptic`: not in Kyber. Skip those cross-references.
