---
name: fix-bug
description: "Use when something is broken (a bug ticket, an error, a regression): read the ticket, build a feedback loop that goes red on the bug, find the cause, fix it, prove it on the same surface, and open the PR."
metadata:
  kyber-version: "1"
  origin: kyber
---

### Fix a bug

Kyber's bug playbook. It runs poteto-mode's **Bug fix** playbook (`playbooks/bug-fix.md`) with Matt's `diagnosing-bugs` as the method. Read both: Bug fix's stance holds (you own the task, delegate the investigation and the fix, every shipped line traces to runtime evidence, revert what a refuted hypothesis motivated), and `diagnosing-bugs` supplies the phases. The steps below replace Bug fix's numbered list.

1. [checkpoint: requirements] **Read the bug.** For a ticket reference, read it through the run block's `ticket-tracker` slot (read only) and take its work brief. Restate the symptom as reported, the expected behavior, where it was seen (version, environment, project), the acceptance criteria and what's out of scope. The first criterion is always "the original repro passes". A ticket with no criteria gets drafted ones, marked as drafted; don't present them as the ticket's.
2. **Build the feedback loop and reproduce.** `diagnosing-bugs` Phases 1 and 2, on the matching surface through the control skill (poteto-mode's Non-negotiables). Drive the surface yourself as far as it goes before naming anything only a person can do. For a symptom in a browser UI, the loop is a Playwright script against the running app (`diagnosing-bugs` loop 4). Show the red-capable command and its redacted output. If no loop can be built, that is the run's result: report what you tried and what's needed (`diagnosing-bugs`, "When you genuinely cannot build a loop"), and finish the run as `stopped`.
3. **Find the cause.** `diagnosing-bugs` Phases 3 and 4, with Bug fix step 2's binary search: three to five ranked, falsifiable hypotheses seeded by a trace and the `why` skill, then one-variable probes with tagged debug logs until one mechanism survives on runtime evidence.
4. [checkpoint: design] **Plan the fix.** The summary shows the ranked hypotheses with what ruled each out, the surviving mechanism with its evidence, and the fix shape. `architect` first when the fix crosses a function boundary. Decide here whether a regression test is cheap: there is a correct seam (`diagnosing-bugs` Phase 5) and the test isn't expensive, integration-heavy or unclear. When it isn't cheap, skip it and say why; the step 2 loop is the proof instead.
5. [checkpoint: build] **Fix.** Delegate to a subagent on the run block's `bug-fix` role, with the scope, the loop command and the cheap-test decision. With a cheap test: turn the minimised repro into a failing test (the `tdd` skill as the run block resolves it; the RED review gate doesn't apply to bug fixes), commit it, then commit the fix on top, so the failing repro lands before the fix in history. The smallest change the evidence justifies ships.
6. [checkpoint: verify] **Prove it.** Fetch the base branch, rebase onto it, then on that branch: re-run the step 2 loop against the original, un-minimised scenario on the same surface, run the regression test if there is one, and run the repo's own checks (its test, lint and typecheck commands). Show one passing test or recorded live check per acceptance criterion, with the command and its output. "Inconclusive" or wrong-surface is not a pass. When the diff changes something a person sees in a browser, the run block's `ui-proof` slot proves it. A fill that verifies an open PR runs after step 7 opens it; this step then records `UI proof: pending`. Then `diagnosing-bugs` Phase 6: grep out every `[DEBUG-` tag and delete throwaway harnesses.
7. [checkpoint: pr] **Open the PR.** Run Kyber's `open-pr` playbook. The surviving hypothesis goes in the PR body, so the next debugger learns from it.

**Reply:** what was broken, the root cause, the fix, and how you proved it, with the failing-then-passing output verbatim and the per-criterion evidence table.
