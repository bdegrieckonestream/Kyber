---
name: pr
description: "Kyber team extension of the pr skill: the repo's PR template is the body, the PR opens as a draft, the repo's PR validator runs offline on the drafted body first, and UI PRs get the os-test-ui question. The router loads it in place of pr; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: pr
---

Use the `pr` skill ([skills/pr/SKILL.md](../../../skills/pr/SKILL.md)) unchanged: it decides what Summary, Evidence and Merge Danger say. Then apply the rules below. Where they differ from `pr`, these rules take precedence. Before applying them, check the target repo's own rules (`AGENTS.md`, `.cursor/rules`, its PR template); where the repo says otherwise, the repo wins, and say so.

## Rule 1: the PR is a draft

Open every PR as a draft and leave it draft. Never mark it ready, not even to see what a validation bot says; Ben marks it ready.

## Rule 2: the repo's PR template is the body

Start from the target repo's own template. Fill it in; never replace it.

1. Find the template and the repo's validator (run from the target repo):

   ```bash
   python <this skill>/scripts/find_pr_validator.py
   ```

   It prints `template:` (usually `.github/pull_request_template.md`) and `validator:` (a file, or `none`). A validator that lives in another repo (a shared action) is downloaded with `gh api` to a temp file.
2. Copy the template file verbatim into a draft body file. Keep every heading exactly as written, including trailing ` ##`, capitalization (`Jira ticket numbers` vs `Jira Ticket Numbers`) and bullet style. Replace the `&nbsp;` placeholders and tick boxes; leave the italic hint lines.
3. Put the `pr` sections inside the template's sections (table below). Never add a `## Summary`, `## Evidence` or `## Merge Danger` heading, and never delete a template section.
4. The **Jira** section stays. Use the key the user, the spec or the branch name gives (`AIENG-####`; legacy `XF-####` is still accepted). Never invent one and never leave the template's `0000` example. If there is no key, ask.
5. Run the validator locally on the draft body (Rule 3) before opening the PR.

Template wording changes over time. Always read the live template rather than quoting one from memory.

### Where the `pr` sections go

| `pr` section | Python AIS templates (`xperiflow`, `xperiflow-business-rules`, and the repos using the shared action) | `synapse` | `onestack` |
| --- | --- | --- | --- |
| Summary (visual) | Under the `Summary of changes` bullet | Under `What changed and why` | Under `Summary of changes` |
| Evidence (Before/After) | Under `Testing Notes`: `Pytest` for test runs, `Manual Testing` (xperiflow) or `Testing Steps` (business-rules) for screenshots, clips and output | `Manual testing` line under Test plan; screenshots and videos in `Screenshots or videos (if UI change)` | `Unit Tests` and `Manual Testing` bullets; screenshots in `Screenshots or videos` |
| Merge Danger | In the `Dependencies` bullet, after the dependency itself (or `N/A`); business-rules also repeats it under `Are there any downstream dependencies?` | In the `Dependencies` bullet | In the `Dependencies` bullet |

For a template not in this table, pick the same way: Summary under the "what changed" bullet, Evidence under the testing section, Merge Danger under dependencies or downstream impact. If nothing fits, say so in the final report and ask where it should go.

Write the Merge Danger line in plain text, for example `Merge Danger: two-way door. Blast radius: save path only.`

### Formatting the validators punish

A body that breaks these reads as empty to the validation bot even though it is full of text.

- **No `#` heading of your own, anywhere.** The business-rules validator ends a section at the first `##` it sees, so a `###` sub-heading (or a `+## x` line in a diff block) hides everything after it. Use bold labels and plain lines instead. Mermaid, trees and diffs are fine if no line contains `##`.
- **Description bullets begin with plain text.** The business-rules validator reads each Description bullet up to its first `*`. Begin each bullet with a plain sentence (no `*`, no `**bold**`), and put the visual after that sentence. The xperiflow validator tolerates `*`; plain text is safe for both.
- **Visuals go inside the bullet.** Indent the fenced block so it belongs to the bullet. Keep the bullet's first line non-empty.
- **Checkboxes use `-`**, as the template does.
- **Tick only what is accurate.** The checklist is audited and an inaccurate one is auto-rejected. A box about labels, milestone or reviewers (`Proper labels and milestones have been assigned`, `Two reviewers have been requested`) stays unticked until those are set; tell Ben it is left to do. For `Implementation Details`, tick exactly one option and make it the accurate one (usually `Developer + Agent`); ask if unsure.

## Rule 3: run the repo's validator on the drafted body

The workflows validate the PR body with a github-script module that reads the PR from the GitHub API. [scripts/validate_pr_body.mjs](scripts/validate_pr_body.mjs) runs that same module offline against a body file:

```bash
node <this skill>/scripts/validate_pr_body.mjs \
  --validator <path printed by find_pr_validator.py> \
  --body <draft body file> \
  --repo <owner/name> [--author <login>] [--base <git ref>]
```

`--base` (for example `origin/dev`) feeds the validator the changed files from `git diff`, for validators that check PR size. Node 18 or later is needed. Exit 0 means pass, 1 means the validator's failure comment is printed, 2 means the validator called something the harness does not fake (then say so and skip, do not guess).

Read the result in two groups:

1. **Body failures** (missing section, empty bullet, no Jira key, no Type of Change, empty Testing Notes): fix the draft and rerun until clean.
2. **Sidebar items**: labels, milestone and two human reviewers cannot exist before the PR does, so the script fakes them as satisfied. After the PR exists they are still required (xperiflow: at least one label, a milestone, 2 reviewers; business-rules: 2 reviewers). Setting them is Ben's; list what is still missing in the report. Where the environment's tools can do it (`gh pr edit` on his machine), do it only if he asked.

Why this matters: the workflows skip draft PRs, so a draft opens green and the validator first runs when the PR is marked ready or its body is edited. The local run is the only check before then.

If `find_pr_validator.py` prints `validator: none`, say that in the final report ("no validator found in this repo") and follow the template by hand, still applying the formatting rules above.

### Known repos

Read from GitHub on 2026-12-08. Re-run `find_pr_validator.py` rather than trusting this table.

| Repo (`DataSenseSoftware/`) | Validator | Checks beyond the body |
| --- | --- | --- |
| `xperiflow` | `.github/scripts/validate-pr.js`, run by the `validate` job in `.github/workflows/main.yml` | at least 1 label, a milestone, 2 human reviewers |
| `xperiflow-business-rules` | `.github/actions/validate-pr/validate-pr.js` (composite action), run by `pr_template_validation.yml` | 2 reviewers (labels not checked) |
| `ais-sdk-sensibleai`, `ais-frameworks`, `ais-for`, `ai-plugins`, `ais-xperiflow-cloud-tools`, `ais-data-tools`, `ais-anomaly-detector` | `pr_template_validation.yml` calls `xperiflow-business-rules/.github/actions/validate-pr@dev`; no copy in the repo | as business-rules |
| `ai-rpm` | `.github/scripts/validate-pr.js` | not read |
| `onecore`, `onestream-python` | `.github/scripts/validate-pr.js` (`pr-standards.yaml`, `pr-validation.yml`); different sections (What, Why, How, Jira Ticket, Testing, Implementation Details in `onecore`) | label, 2 reviewers, size limits; `onecore` reads the changed files |
| `synapse`, `onestack`, `wernicke` | none found (`synapse` has `ci.yml`, `format.yml`, `spec-sync.yml`; `onestack` only `publish-package.yml`; `wernicke` has `ensure-pr-milestone.yml` for the milestone) | a human reads the template; still follow it |

Other `ais-*` repos with a `pr_template_validation.yml` were not each read; only the ones in the third row were confirmed to call the shared action.

## Rule 4: UI changes get the `os-test-ui` question

A PR has UI changes when its diff alters what a person sees in a browser: React or Next components, styles, Dash layouts, front-end templates, copy shown on screen. Docs-only, tests-only, CI-only, and automated SDK-sync PRs are not UI changes; skip this rule for them.

For a UI PR, ask Ben whether to run `os-test-ui`, and never run it without his answer. Use the question tool if there is one, otherwise ask in chat. Offer:

1. Run `os-test-ui` on this PR and put its evidence in the Evidence section. Picking this also approves what the skill does to publish that evidence (below), so say so in the question.
2. Evidence from something else: screenshots or clips he supplies, or ones taken with the Playwright MCP.
3. Skip: Evidence says "UI not verified" and the final report says why.

If there is no one to ask (an unattended cloud run, a check-in level of `none`, or a build worker that doesn't write the PR body), do not run it. Write "UI not verified" in Evidence and flag it in the final report. In a build run, the orchestrator asks, because only it writes the PR body.

If `os-test-ui` isn't installed (it lives in ben-datasense-workflows until Kyber ships it), or the repo isn't Synapse (its procedure is Synapse-only), offer only options 2 and 3.

### If he picks 1

`os-test-ui` verifies an existing PR (its first step takes a PR number), so the order is: open the draft PR first with Evidence saying `UI verification: os-test-ui run pending`, run the skill, then replace that line with the result and run the validator on the edited body again.

- **What goes in Evidence.** The skill's evidence is clips first, screenshots second. Use the base-build clip or screenshot as **Before** and the PR-build one as **After**, the auditor's verdict line, and the path to its `report.md`. Claims the skill marks Blocked or impossible are listed as not verified; never describe them as passing.
- **How the media gets into the body.** Follow `os-test-ui`'s "Media in the PR description" step: it uploads with `gh pr comment --attach` under Ben's own `gh` login, verifies the comment, copies the `user-attachments` URLs into the description with `gh pr edit --body-file`, and reduces the comment to a one-line pointer. Do not use `ManagePullRequest` or `/opt/cursor/artifacts` paths for this media: they turn videos into `cursor.com` links that reviewers cannot open. Change only the Evidence text in the body and diff the body before and after.
- **No separate report comment** unless he asks for one.

`os-test-ui` runs the PR and its merge-base build side by side against a local Xperiflow engine with real data, and never accepts mock-backed passes: a state the engine cannot produce is reported as Blocked. On a cloud VM without an engine holding the right data, its claims come back Blocked rather than faked; say that to Ben.
