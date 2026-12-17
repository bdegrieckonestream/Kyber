---
name: diagnosing-bugs
description: "Kyber extension of diagnosing-bugs: for a Synapse or Xperiflow bug, Phases 1 and 2 build the loop on the surface os-bug-repro brings up, real data first (the reporter's pulled project, else a sim, the hermetic fake last) and capture before and after screenshots of UI bugs. The router loads it in place of diagnosing-bugs; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: diagnosing-bugs
---

Use the `diagnosing-bugs` skill (the Kyber base plugin's `skills/diagnosing-bugs/SKILL.md`) unchanged. Then apply the rules below. Where they differ, these take precedence. A code repo's own rules still win; say so when they do.

1. **The surface comes from os-bug-repro.** When the bug is in Synapse, Xperiflow or a Websmith dashboard, read Kyber's [`os-bug-repro`](../../../skills/os-bug-repro/SKILL.md) before Phase 1. It reads the ticket's project and AI environment, picks the backend tier (real data first) and brings it up. Phase 1's loop runs against that surface. Bugs in other repos follow `diagnosing-bugs` alone.
2. **A UI bug's loop is a Playwright spec.** On the project and sim tiers it runs against the live engine; only on the fake tier does it live in Synapse's `e2e/hermetic/`. When it goes red, take the `before` screenshot (os-bug-repro step 4) and show it in the Phase 2 output beside the redacted command.
3. **The tier is part of the evidence.** Say which tier reproduced the bug, and for anything below the project tier, why the real project couldn't be used. A repro on the fake tier is reported with `fake backend` on each image.
4. **No loop is a result.** When only the reporter's project reproduces the bug and this machine can't pull it (a Linux cloud VM today) or Azure blocks the pull, Phase 1's "When you genuinely cannot build a loop" applies: report what the sim and fake tiers showed and what's needed.
