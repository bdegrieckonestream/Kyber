---
name: principle-guard-the-context-window
description: "Apply when context is filling up: large outputs, long files, repeated reads, fan-out planning. Route bulk to subagents; keep summaries in the main thread, not raw payloads."
disable-model-invocation: true
metadata:
  kyber-version: "1"
  origin: pstack
  upstream-repo: https://github.com/cursor/plugins
  upstream-path: pstack/skills/principle-guard-the-context-window
  upstream-commit: 69cc6836c79e0fe9ec02748f638d76b2caf0f554
---

# Guard the Context Window

**Why:** Context overflow degrades reasoning quality, creates compression artifacts, and halts progress.

**Pattern:**
- **Size phases and cap scope.** Limit files per phase, set turn budgets, account for mechanism costs.
