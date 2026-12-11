---
name: demo-feature
description: Fixture playbook. Use when the task adds a capability.
metadata:
  kyber-version: "1"
  origin: pstack
  upstream-repo: https://github.com/cursor/plugins
  upstream-path: pstack/skills/poteto-mode/playbooks/feature.md
  upstream-commit: 69cc6836c79e0fe9ec02748f638d76b2caf0f554
---

### Feature

1. Trace the affected subsystem.
2. `architect` for the shape. [checkpoint: design]
3. Verify with the repo's verification skill. Let the user choose between os-test-ui and visual-parity. [checkpoint: verify]
4. Run **Opening a PR**. [checkpoint: pr]
