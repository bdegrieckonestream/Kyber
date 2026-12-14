---
name: small-feature
description: "Use for a small feature or a single ticket that adds or changes behavior in one repo and ships as one PR: read the ticket, design the shape, write one failing acceptance test per criterion through the RED review gate, build, prove, and open the PR."
metadata:
  kyber-version: "1"
  origin: kyber
---

### Small feature or ticket

Kyber's playbook for one ticket's worth of new behavior. It runs poteto-mode's **Feature** playbook (`playbooks/feature.md`) at the size of one PR. Read it: its stance holds (you own the design, delegate implementation, stay in the lead), and so do its rules for delegation, `arena` and commits. The steps below replace Feature's numbered list.

Small means one repo, one PR and no spec document. When the work needs a spec, splits into several tickets, or spans repos, it's the build playbook's job: say so at the requirements checkpoint and re-route.

1. [checkpoint: requirements] **Read the ticket.** For a ticket reference, read it through the run block's `ticket-tracker` slot (read only) and take its work brief. Restate the goal, numbered acceptance criteria each checkable by a command, test or live check, what's out of scope, and open questions. A ticket with no criteria gets drafted ones, marked as drafted. Without a ticket, draft them from the request the same way.
2. **Trace** the affected subsystem.
3. [checkpoint: design] **Shape it.** `architect` for the shape, then Feature step 3's throughput checkpoint as four items (`n/a: <reason>` where a dimension doesn't apply; one owner is the usual answer at this size, so name why).
4. [checkpoint: build] **RED tests.** The `tdd` skill as the run block resolves it: the seams under test, one failing acceptance test per criterion, the RED review gate by a reviewer that didn't write them, then the frozen `test: RED` commit. The checkpoint summary shows the seams, a criterion-to-test table, the red output and the frozen commit's SHA.
5. [checkpoint: build] **Build.** Delegate to a subagent on the run block's `feature, refactoring` role per Feature step 4 (named data shape, file paths, success criteria; `arena` when the implementation admits several valid shapes). Its scope includes the frozen tests, which it makes pass and never edits, and the red → green loop inside them. Rebase into small, ordered commits.
6. [checkpoint: verify] **Prove it.** Fetch the base branch, rebase onto it, then on that branch: run every frozen test and the repo's own checks (its test, lint and typecheck commands), show `git diff <RED SHA> HEAD -- <frozen test files>`, and check the behavior on the matching surface. Show one passing test or recorded live check per acceptance criterion, with the command and its output. "Inconclusive" or wrong-surface is not a pass. When the diff changes something a person sees in a browser, the run block's `ui-proof` slot proves it. A fill that verifies an open PR runs after step 8 opens it; this step then records `UI proof: pending`.
7. [checkpoint: design] **Contested design.** If the shape was contested at step 3 or changed during step 5, `interrogate` before the PR. Otherwise mark this step `n/a`.
8. [checkpoint: pr] **Open the PR.** Run Kyber's `open-pr` playbook.

**Reply:** what you built, what you chose and why, the per-criterion evidence table, and open decisions.
