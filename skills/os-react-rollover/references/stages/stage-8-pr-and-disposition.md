# Stage 8: PR preparation and legacy disposition

**0001:** Stage 9 (merge and record disposition); P11 C# disposition ledger; P2 9.12 Websmith disposition; P6 9.9 (L5 pin, merge check); P3 9.10 and 9.12. **Readiness:** draft-able with known gaps (ran once, Features > Library run 02: draft PR [DataSenseSoftware/synapse#160](https://github.com/DataSenseSoftware/synapse/pull/160); every external action needs the user's approval; where Keep-as-DataFlow items land is undecided, OQ-17).

## Purpose

Leave the work in a state a human can merge: a disposition record for every piece of legacy code the rollover read, PR descriptions that carry the evidence and the open decisions, and branches published only when the user says so.

## Inputs

- G7 approved; the Verification Report; `brainstorming/requirements.yaml` and its rendered document; `run/decisions.md`.
- `evidence/legacy/` (`lens-runs/`, `00-page.md`) for every C# member traced; Stage 3 state cards.
- `.github/pull_request_template.md` in the Synapse worktree; the xperiflow PR template if an L2 lane exists.

## Procedure

1. **C# disposition ledger** (`designs/0001-csharp-disposition-{page}.md`, P11): every C# member the Lens traced for this page, classified Delete (presentation or orchestration React now owns), Moved to Xperiflow (rule or computation now enforced there), Keep as DataFlow (OneStream-owned state the React app still needs; location "DataFlow (location TBD)" until OQ-17), or Shared, decide later (used by a page not yet rolled over). Cite each member by file and line at the pinned commit. Add the Websmith disposition (P2 9.12) for embedded content.
2. **Packet close-out:** update `index.md` (artifacts table, outcome), the register's statuses, and the shared-surface and relocated items the next rollovers must receive.
3. **Draft PR bodies** in `run/pr-body-synapse.md` (and `run/pr-body-xperiflow.md` if L2): fill every section of the target repo's own `.github/pull_request_template.md`, which wins over a PR skill's copy (`sk-create-xperiflow-pr` Template C lacks Synapse's "Confirmed CI is green" test-plan line and three checklist items, run 02) (summary, dependencies, screenshots and videos from the evidence packs, copied to the agent store's `media/` folder and embedded inline as GitHub user-attachments, never links or committed files ([README](README.md#no-media-in-git)), Jira, type of change, test plan with the CI list and manual steps, checklist). Add: the P3 banner text and count of unreviewed decisions (zero after G7), the attention list, the waiver count by kind, the Loss Register summary, and a link to the packet. With an L2 lane, the test plan names the xperiflow commit the live checks ran on; if the PR head is newer, say so in both bodies and on the G8 card (run 03 opened the xperiflow PR with the live check after the 7-layer refactor still pending, IN-2).
4. **G8 Publish**, one approval per action, in this order when lanes exist. Before each push, check the branch diff for image and video files ([README](README.md#no-media-in-git)); any hit stops the push.
   1. push the xperiflow branch and open it as a draft PR;
   2. dispatch `spec-sync.yml` into the Synapse rollover branch with the xperiflow PR head (L3), or keep the local provisional sync;
   3. push the Synapse branch and open a draft PR with the drafted body (the `sk-create-xperiflow-pr` skill may fill the form). Check the milestone the user named against `gh api repos/<owner>/<repo>/milestones --jq '.[].title'` before G8; with no exact match, ask, or in an unattended run take the one clear match and say so on the card and in the PR record (run 02: "v1.0" asked, `1.0.0` set);
   4. after the xperiflow PR merges (a human merges it), re-sync to the merged `dev` commit (L5) and confirm `SPEC_SOURCE.md` names a commit on xperiflow `dev`.
5. **Sign-offs on the PR:** once the PR exists, ask the user to replace the in-session Baseline and Completion quotes with PR approvals on `requirements.yaml` (P3 9.10); quote each approval link into the register.
6. **Record the result** in `rollover-state.yaml`: PR links, then `merged` only when the user reports the merge. The agent never merges.

## Outputs

`designs/0001-csharp-disposition-{page}.md`, `run/pr-body-*.md`, an updated packet `index.md`; after G8, pushed branches and draft PRs.

## Gate G8

Each external action above is its own approval. Without it, the stage ends with everything committed locally and the PR bodies drafted.

## Tools

`git push` and `gh pr create --draft` (only after approval); `gh workflow run spec-sync.yml` (only after approval); `sk-create-xperiflow-pr` or `sk-create-ais-pr`.

## Guardrails

- Never push, open or update a PR, request reviewers, dispatch a workflow, or merge without the user's approval for that specific action in this session.
- Never push to `dev` or any shared branch.
- No `ods item push`. A DataFlow change is the user's hand-off.

## Gaps logged

- **Merge check not built** (P6 9.9): Synapse CI does not yet fail a PR whose `SPEC_SOURCE.md` names a commit off xperiflow `dev`; step 4.4 is a manual check.
- **Product parity matrix** (P3 9.12) is product-wide and has no generator; this stage records only this page's rows in the register.
- **PR-approval sign-offs need CODEOWNERS** (P3-OQ-10); until then the quotes name who approved and where.
