---
name: demo-feature
description: Fixture playbook. Use when the task adds a capability.
metadata:
  kyber-version: "2"
  origin: pstack
  upstream-repo: https://github.com/cursor/plugins
  upstream-path: pstack/skills/poteto-mode/playbooks/feature.md
  upstream-commit: 1111111111111111111111111111111111111111
---

### Feature

1. Trace the affected subsystem and its callers.
2. `architect` for the shape. [checkpoint: design]
3. Verify with the repo's verification skill. If the diff touches Synapse UI, use **os-test-ui**. [checkpoint: verify]
4. Run **Opening a PR**. [checkpoint: pr]
