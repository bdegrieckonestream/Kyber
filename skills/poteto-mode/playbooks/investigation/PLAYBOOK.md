---
name: investigation
description: "Use for read-only questions that need a cited explanation or a recommendation, not a code change."
metadata:
  kyber-version: "1"
  origin: pstack
  upstream-repo: https://github.com/cursor/plugins
  upstream-path: pstack/skills/poteto-mode/playbooks/investigation.md
  upstream-commit: 69cc6836c79e0fe9ec02748f638d76b2caf0f554
---

### Investigation

**You own the answer. Plan, route, write.**

Investigation requests are read-only. They produce a cited explanation or a recommendation, not a code change.

1. Trace the code the question is about. For motivation questions, also route through the **why** skill.
2. Throughput checkpoint stays one line: `throughput checkpoint: n/a, read-only investigation`.
3. Produce the output (Overview / Key Concepts / How It Works / Where Things Live / Gotchas), or a recommendation with a tradeoffs table if the request is a decision between alternatives.
4. Apply the **unslop** skill to the reply.

No PR, no babysit, no `architect` unless the investigation precedes a code change. If it does, hand back to the user and re-route to Bug fix or Feature.

**Reply:** the investigation output. For "are we sure?" answers, include your real judgment with reasons. Push back if the premise is wrong (see Autonomy).
