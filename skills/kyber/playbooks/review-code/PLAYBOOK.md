---
name: review-code
description: "Use to review someone's PR or a branch: pin what changed and what it was meant to do, run the repo's checks on it, review it on standards and spec with evidence for every finding, and draft one non-blocking review that posts only after the checkpoint."
metadata:
  kyber-version: "1"
  origin: kyber
---

### Review code

Kyber's playbook for reviewing a PR or branch that this run didn't write. Matt's `code-review` skill, as the run block resolves it, does the review. To check the run's own work, use the verify step of the playbook that built it instead.

Never push to, approve, request changes on, or merge the PR under review, and never change its branch.

1. [checkpoint: requirements] **Pin the review.** The PR or branch, its base, and the fixed point (the merge base with that base, fetched fresh). The spec: the ticket the PR names, read through the run block's `ticket-tracker` slot, or a spec file where the `docs-layout` slot puts specs. Restate what the change was meant to do and its acceptance criteria. With no spec, say so; the review runs on standards alone.
2. **Check it out.** Read the PR with `gh pr view` and `gh pr diff`. Check out its head in a worktree off the fetched base, never in the user's own checkout.
3. [checkpoint: verify] **Run its checks.** On the PR head, run the repo's own test, lint and typecheck commands and keep each command with its result. A failing check is a finding with its output. When the diff changes something a person sees in a browser and an acceptance criterion needs a live check, the run block's `ui-proof` slot is the proof. When its fill can't run on this machine (a setup check fails, a needed service is missing), mark those criteria "UI not verified" and say why.
4. **Review.** Run `code-review` with the fixed point and the spec from step 1. Each finding quotes its hunk; a claim that something breaks names the command or repro behind it, and anything without one is a question, not a finding.
5. [checkpoint: pr] **Draft the review.** The summary is the review as it would post: numbered findings under their axis, each marked blocking or non-blocking, with file and line, plus the check results from step 3. Posting is a write outside the repo, so the run stops here before posting at every check-in level. Once cleared, post one GitHub review with one comment per finding on its line, submitted as `COMMENT`, never `APPROVE` or `REQUEST_CHANGES`, and with no summary body. Approving or blocking is the user's call. Report the review's URL.

**Reply:** the verdict in one line, the numbered findings, the check results, and what wasn't verified.
