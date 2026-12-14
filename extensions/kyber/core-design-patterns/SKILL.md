---
name: core-design-patterns
description: "Kyber team extension of the core-design-patterns skill: it applies only in team Python repos, where onestream-developer's architecture rules are the house standard. Everywhere else Kyber skips it and uses codebase-design and the subtract-first principles. The router loads it in place of core-design-patterns; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: core-design-patterns
---

Decide first whether `core-design-patterns` applies. Only when it does, use the skill ([skills/core-design-patterns/SKILL.md](../../../skills/core-design-patterns/SKILL.md)) unchanged.

## When it applies

It applies only in a **team Python repo**. Both must hold for the repo, or the monorepo package, that the change is in:

1. **Python.** A `pyproject.toml`, `setup.py` or `setup.cfg` sits at its root.
2. **onestream-developer's rules are the house standard there.** The repo carries onestream-developer's architecture rule (`core-architecture-principles` in `.cursor/rules/` or `.claude/rules/`) or its `core-design-patterns` skill, or its `AGENTS.md` or `CONTRIBUTING.md` says to follow onestream-developer's standards.

The GitHub org alone doesn't decide it. A Python repo under `DataSenseSoftware` without those markers doesn't qualify.

Ben can ask for the skill by name anywhere (`/core-design-patterns`). Then use it, and say in one line that the repo isn't a team Python repo and the skill pulls against `codebase-design` there.

## When it doesn't apply

Don't load the skill. Say in one line that it was skipped and why, and design with these instead:

- [`codebase-design`](../../../skills/codebase-design/SKILL.md): deep modules, and a seam only where a second adapter exists.
- [`principle-subtract-before-you-add`](../../../skills/principle-subtract-before-you-add/SKILL.md) and [`principle-laziness-protocol`](../../../skills/principle-laziness-protocol/SKILL.md): remove before you build, and make the smallest change.

## Inside a team Python repo

There the repo's rules win (the repo-first rule every Kyber extension follows). Where `core-design-patterns` or the repo's architecture rule asks for an interface, extension point or factory that `codebase-design` or the subtract-first principles would leave out, follow the repo. Say so once in the reply, so Ben sees which standard shaped the design.
