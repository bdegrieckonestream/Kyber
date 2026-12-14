---
name: core-designflow-structure
description: "Kyber team extension of the core-designflow-structure skill: DesignFlow is opt-in. It runs only when Ben asks for a DesignFlow or the task continues an existing designflows/<name>/ folder; a playbook's design step uses architect instead. The router loads it in place of core-designflow-structure; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: core-designflow-structure
---

DesignFlow is an opt-in skill in Kyber. Decide first whether this task asked for it. Only when it did, use `core-designflow-structure` ([skills/core-designflow-structure/SKILL.md](../../../skills/core-designflow-structure/SKILL.md)) unchanged, then apply the rules below. Where they differ from it, these rules take precedence. Before applying them, check the repo's own rules; where the repo says otherwise, the repo wins, and say so.

## When it runs

Run it only when one of these holds:

- Ben asks for a DesignFlow by name, or types `/core-designflow-structure`.
- The task continues a DesignFlow that already exists: it names or works inside a `designflows/<name>/` folder.

Otherwise don't load it. A playbook's design step never starts a DesignFlow, and neither does a trigger that matched on general words such as "design process" or "subsystem". Design the change with [`architect`](../../../skills/architect/SKILL.md), or [`arena`](../../../skills/arena/SKILL.md) for a large design. If the task looks like a new product or subsystem that several teams will build on for years, say once that a DesignFlow may fit and that Ben can ask for one. Don't stop the run for it.

## Inside a DesignFlow

- A DesignFlow is long-lived design documents, not a run's working notes. A Kyber run's own brainstorming, specs and verifications still go in the repo's `docs/worklog/`, as the Kyber team extension of `domain-modeling` says.
- For a review of DesignFlow artifacts, use `core-designflow-juval-lowy-critic` through its Kyber team extension.
