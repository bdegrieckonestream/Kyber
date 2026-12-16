---
name: open-pr
description: "Use at the end of every other playbook, or when asked to write or open the PR for finished work: re-run the checks on the final branch, draft the body from the repo's PR template through the pr skill, validate it offline, and open the PR (a draft when `pr.draft` is on) with the run record attached."
metadata:
  kyber-version: "2"
  origin: kyber
---

### Open a PR

Kyber's PR playbook. It replaces poteto-mode's **Opening a PR** (`playbooks/opening-a-pr.md`) wherever any playbook says to run it. The `pr` skill, as the run block resolves it, writes the body; a layer's or the user's `pr` extension may add the repo's template and validator. Opening a PR doesn't start a babysit.

1. [checkpoint: build] **Tidy the branch.** Work on the run's branch off a freshly fetched base, with unrelated work kept out of it. Run `no-comments` over the diff (Kyber doesn't ship `/deslop`). Rebase into small, landable commits.
2. [checkpoint: verify] **Final evidence.** Fetch the base again, rebase if it moved, and re-run the repo's own checks on the final branch. Carry over the run's per-criterion evidence table from its proof step, re-running any check whose code changed since. A PR-only task with no earlier proof step runs the repo's checks here and lists what they cover. A worker's "done" is not evidence; only commands and their results are.
3. **Draft.** The title follows the repo's convention, else `type(scope): subject` naming a real symbol. The body comes from the `pr` skill as resolved: the repo's PR template filled in when it has one, the ticket reference, the evidence table, and `UI proof: pending` when the run marked it. When the repo or the resolved `pr` skill names a PR body validator, run it on the draft and fix the body until it passes.
4. [checkpoint: pr] **Review the draft.** The summary is the title, the body, the diff summary and any validator result. When this checkpoint stops, its one form carries every open question: those the resolved `pr` skill or the `ui-proof` fill raise, and the router's "anything to change about how this run went?" question.
5. **Open it** through the run's PR tool, against `git.baseBranch` (else the repo's default branch), as a draft when the run block says `pr.draft: yes`. When the run recorded `UI proof: pending`, run the `ui-proof` fill now as the checkpoint settled, and replace that line in the body with its result. Never merge, and never mark a draft ready.
   **PR media** (screenshots, recordings) never goes through the run's PR tool: it can rewrite a file into a link only the agent's owner can open. Post it as one comment with `gh pr comment <pr> --attach <file>#<alt text> ...` under the user's own token, then check the posted comment's `body_html` holds one `<img` per image. When `gh` here is read-only (a cloud worker), pass the files and that command to the coordinator or the user to post, and say so in the reply; don't invent another host, such as an assets branch.
6. **Attach the run record.** Finish the run record with `--pr <url>` and add its Markdown to the PR as one comment.

**Reply:** the PR link, what's left for the user (labels, reviewers, milestone, marking a draft ready), and where the run record, usage line and any feedback entries were written.
