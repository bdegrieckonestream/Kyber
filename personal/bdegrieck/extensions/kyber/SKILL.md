---
name: kyber
description: "Ben's extension of the kyber router: how a run names its branch. The router loads it when the config handle is bdegrieck; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: kyber
---

Use the `kyber` skill ([skills/kyber/SKILL.md](../../../skills/kyber/SKILL.md)) unchanged. Then apply the rule below; where it differs from `kyber`, it takes precedence. Check the repo's own rules first; where the repo names branches differently, the repo wins, and say so.

## Branch names

- Local Cursor: `bdegrieck/{TICKET}_{slug}`.
- Cloud agents: `cursor/{TICKET}_{slug}`, because cloud agents enforce the `cursor/` prefix. When the environment requires more (a suffix, lowercase), add it.

`{TICKET}` is the Jira key, for example `AIENG-123`. With no ticket, drop `{TICKET}_`. `{slug}` is two to five lowercase words joined by hyphens.

Other skills that create branches use this rule through the router; they don't copy it.
