---
name: os-test-ui
description: "Draft. Verify a Synapse (Next.js) UI pull request the way a developer tests it by hand, but with evidence a reviewer can trust - check out the PR and its base in separate worktrees, run both against local Xperiflow with real data, derive a coverage matrix of every feature and interaction the diff adds (each toggle state, tooltip, selector option, and data cardinality, each on a real project: seed the state on the engine when it is missing, never mock it), write claims with quoted expected results before opening a browser, prove each claim with Playwright specs (3 replays on the PR, a failing control on the base), capture screenshots, traces, and request diffs, and let a deterministic auditor write the pass/fail report. Use when the user asks to test, verify, QA, or check a Synapse PR in the browser, run os-test-ui, or produce verification evidence for a PR description. Never posts to GitHub without approval."
metadata:
  kyber-version: "5"
  origin: kyber
---

# Verify a Synapse UI PR (os-test-ui)

Take a PR, exercise **every feature and interaction its diff adds** in the running app, prove or disprove each thing it claims, and hand back a report a reviewer can read in two minutes. The PR description is where claims start, not where coverage ends. You are the verifier, not the builder: take *what to test* from the code and *what is right* from the PR, the ticket, or the user, never from the code.

The design behind every rule is the Playwright PR verification brainstorm (Synapse branch `bdegrieck/playwright-verification-brainstorm`, `docs/worklog/2026-10-13-playwright-pr-verification/`, PV1 to PV9). This skill is its v0, run by hand on the developer's machine.

## Status: DRAFT

- First run: Synapse PR #107 (2026-10-14), two run folders (the first exposed a guard defect). It found a real claim failure (a duplicate request), a red-then-green bug fix, and an accessibility finding. Its feedback is folded in; open gaps are under [Known limits](#known-limits).
- The user sent that run back as too thin: it tested the description's claims and listed five things a user does as "not covered". The follow-up run (`synapse-pr107-20261014-2150`, restarted twice for spec defects) built the [coverage matrix](references/coverage-matrix.md) from the diff and covered all five, mocking what the engine lacked. Step 5 now requires the matrix.
- Synapse PR #119 (2026-10-15, Assign page, 53 claims): the run folder was restarted once (the guard allowlist froze without the Dash iframe's CSP console error), then the counted runs were spoiled twice by the local engine (its DB pool ran out at about 56 of 159 PR replays, and the restart hung with Docker wedged). No valid results were produced; the run stopped on questions for the user. Its feedback is folded in (feedback.md items 8 to 17): case-count guidance, sequential runs, process-cleanup rule, mock template caching, spec patterns.
- Xperiflow PR 7001 (2026-10-15): one live try of the Websmith (Dash) surface, six clips on the local Docker stack, C1 to C3 shown, the bug-fix claims not demonstrable (no weekly or monthly project locally). See [references/websmith-dashboards.md](references/websmith-dashboards.md). That reference is a **draft**.
- Evidence is now **video first**: each claim's replay is saved as a clip (`evidence/clips/c<N>-<slug>-<project>.webm`) and step 13 attaches clips as the primary evidence, screenshots as secondary.
- **Canonical home and scripts.** This skill lives in `ben-datasense-workflows` (`.claude/skills/os-test-ui` and `.cursor/skills/os-test-ui`, kept identical by `scripts/sync_skills.py`). The canonical, SSRF-fixed `scripts/mock_xperiflow.py` is the one in this repo: it validates `--upstream` once at startup (an http(s) URL with a host, else it exits) and forwards only plain paths that start with a single `/`; any other request line (`@other.host/x`, `//other.host/x`, an absolute URL) gets a 400 and a logged warning instead of reaching another host with the caller's `Authorization` header. The copy on `ais-sdk-sensibleai` branch `feature/sai-lens-v0` is unfixed and must not be copied from.
- **Kyber base copy (2026-12-17).** This folder is a copy of the OneStream layer's `skills/os-test-ui` (`bdegrieckonestream/Kyber-OneStream` at `2989b97`), shipped in the Kyber base at its author's request. Only the layout changed: the step-by-step procedure moved to [references/procedure.md](references/procedure.md) to fit Kyber's skill size limit. The base does not fill `ui-proof` with it; a person or the OneStream layer does. The layer's copy is the one to change first.
- **Kyber team layer copy (2026-12-17).** The OneStream Kyber layer's copy of the skill from `ben-datasense-workflows` (`.cursor/skills/os-test-ui` at `f5a879e`), filling the layer's `ui-proof` slot. It adds the Synapse PR #352 fixes: screenshots wait for open menus to settle and use readable seed labels (steps 4, 7 and `support/test.ts`), every image is viewed again before posting, and step 13 defers to the Kyber `open-pr` playbook's step 5 for posting media. Changes to the skill itself still land in `ben-datasense-workflows` first; copy them here.
- Synapse-only for the main procedure. Another onestack app needs its own stack notes in place of [references/synapse-stack.md](references/synapse-stack.md). Websmith dashboards are a second, draft surface (reference file above).

## Before the first run

A machine is ready when `scripts/check_setup.ps1` prints no `FAIL` line. What to install and why: [SETUP.md](SETUP.md). Handing the skill to a teammate to try: [HANDOFF-TEST.md](HANDOFF-TEST.md). If the check fails, stop, show the user its output and the SETUP.md section for each failing line, and do not work around it.

```powershell
& $skill\scripts\check_setup.ps1
```

## When not to run

Stop and say "no UI run needed" when the diff touches no runtime code: docs only, tests only, CI workflows, or an automated SDK sync PR (PV1: a sync has no screens and Synapse cannot block the Xperiflow change behind it).

## Guardrails

- **Read-only on GitHub.** Never review, push, or edit a PR. Offer the report; post it as one comment (step 13) only on the user's explicit request.
- **Use the GitHub CLI (`gh`) for PR work.** `gh` is allowed, and an agent running this skill with the user's own `gh` login uses it to read the PR and to post the evidence comment with the demo video and screenshots attached (step 13), so they show inline on the PR instead of as links from the PR body. A cloud worker's `gh` is often read-only: it reads with `gh` and hands the files and the post command to the coordinator or the user (step 13). `gh` never undrafts, requests reviewers, merges, or resolves threads without the user's GO.
- **Go slow when showing UI.** Demo recordings move slowly: pause on each screen and state, and don't rush clicks or scrolls, so viewers can follow.
- **Use `gh` with the user's token for every PR read and write; never the Cursor GitHub MCP or `ManagePullRequest` for posting.** The MCP is rate-limited and drops its auth ("requires authentication"), and `ManagePullRequest` appends the whole body again and rewrites `![](/opt/cursor/...)` and `<video>` into `cursor.com/agents/<id>/artifacts?path=...` links while still reporting success. On a cloud VM `GH_TOKEN` is the user's PAT; check it with `gh auth status` (see [SETUP.md](SETUP.md#github-cli)).
- **Videos are real uploads, or not posted.** Upload every clip with `gh pr comment --attach` under the user's own `gh` login (not a GitHub App or bot token, not a Cursor artifact upload), so each appears as a bare `https://github.com/user-attachments/assets/<uuid>` URL on its own line and plays inline for everyone. Never post a link to an `.mp4` or `.webm`, a markdown link or `![](...)` to a local path, an artifact page, a `cursor.com` URL, or a `<video src>` with a local path: reviewers cannot open them. Step 13's post-upload check is mandatory, and so is viewing each image before it is posted. **Embedding is a hard step, and it covers the PR description too (Ben, 2026-12-13):** every demo video and screenshot is uploaded with `gh` (or GitHub's own upload) so it renders inline, in the `gh` evidence comment or the `## UI verification` section. Never put a bare artifact link, a `cursor.com` artifact URL, or a file link in the PR body in place of embedded media.
- **Mock-backed passes are never acceptable.** Every claim runs on real Xperiflow data and a real engine response. A state the local projects do not have is built on the engine before the run (a simulator submission, a seeded use case, a dataset: step 4), or the claim is marked `"backend": "impossible"` with the reason and reported as not verified. Never answer a route with the forwarding mock, `page.route`, or an edited response and count it. The plan will not freeze with a `mock` claim, and an `impossible` claim is Blocked, never Pass. Say plainly in the report which claims could not be made real and why.
- **Clips must show the whole walk.** A counted clip is at least 8 s long (the auditor measures it), paced so a viewer can follow each step, and ends on the settled result. Use `support/walk.ts` (`open`, `step`, `beat`) in claim specs, not bare `click()` chains; the harness records 1440x900 and holds the last frame for 4 s. If a claim is genuinely quick, or the upload size is the constraint, do not shorten: combine the claims of one area into a single clip (step 13) and list it in each claim's `combined_clips`.
- **Never touch the user's checkouts.** No branch switch in a main checkout, no edits there; read its `.env` and `.npmrc` only. Work in detached worktrees under `<repo>-worktrees/<user>/`.
- **Never change product code or a test to make a check pass.** The PR worktree stays clean except the mapping file `stack.ps1` edits and restores.
- **Writes are evidence, with the user's approval.** A reviewer trusts a page that saved something more than one that only rendered, so every page with a write gets one. At intake (step 1), list the page's writes and their undo, put them in `$run\questions.md`, and get the user's approval and choice of project before the plan is frozen. Then:
  - **Do the write and undo it in the same test** where the UI allows (add a generator, then delete that instance; add a location or an event occurrence, then delete it; assign a target, then uncheck and save). Name what you create `os-test-ui <run stamp>` so it is findable if an undo fails, and list every write and undo in `states.md`.
  - **A button that starts a job only opens its dialog**, which the spec screenshots and cancels: Auto Generate Features, Auto-Assign, Run Pipeline, Run Deploy, Run Rebuild, Run prediction now, a file upload. Run one only when the user asks for that job by name.
  - **A write with no undo** (Unassign All, a bulk delete) stays dialog-only unless the user approved it by name.
  - Without approval the run is read-only: GETs and documented read-only query POSTs (for example `analytics/timeseries`) only, and any state that needs a write is seeded on the local engine before the run (step 4) or the claim is marked impossible. Seeding a disposable local engine (a simulator submission, a use case row) is test setup, not a spec write: list it in `states.md`; do it only on an engine the user gave you, never on a shared or production one.
- **No forced state against a live backend.** Live specs never use `page.route`, `addInitScript`, `page.evaluate`, or `waitForTimeout`; the auditor marks such claims Unverified. It scans every `.ts` in `$run\specs\`, helpers included. The one exception is the harness's `support/walk.ts`, whose pacing beats and cursor overlay change only what the video shows (step 7).
- **Never stop a process you did not start.** The user's own dev server (often on 3000 or 3200) stays up. `stack.ps1` refuses a busy port. Stop only PIDs this run started: `stack.ps1 down` (its pid files under `$run\stack\`) and the PID you got when you launched the mock. **Never** kill by command-line pattern (`playwright`, `mock_xperiflow`, `node`): that also hits the Playwright MCP, another agent's run, and the user's tools (PR #119's cleanup did). If a stray process of yours is left, find it by the PID you recorded, or ask.
- **Credentials stay where they are.** Never print, copy, or write `.npmrc` or `.env` values; `npm ci --userconfig` reads the main checkout's `.npmrc` in place.
- **Only the auditor says Pass.** Do not write a verdict by hand, and do not soften one in your summary.
- **Questions for the user live in a file, and the chat links to it.** Whenever you need the user (an expired feed credential, a write that needs approval, a missing source, a choice between two readings of the ticket), append each question to `$run\questions.md` as a numbered `## Q<n>` heading with what you found and the options. Your chat message then lists every open question, one line each, with an absolute-path link to the file holding it, for example `1. Approve a Project Copy of project 7? See [questions.md](C:\Users\me\AppData\Local\os-test-ui\harness\runs\synapse-pr107-...\questions.md)`. A question in the chat with no file, or a file the chat does not link, is not asked. If the question sits in another file (a spec, `states.md`), link that file instead.

## Variables used below

```powershell
$skill = '<the folder holding this SKILL.md>'   # in a Kyber run, the path the run block gives for the ui-proof fill, without SKILL.md
$main  = & (Join-Path $skill 'scripts/synapse_path.ps1')   # the user's main checkout (read only): OS_TEST_UI_SYNAPSE, else C:\dev\repos\ai-xperiflow\synapse, /agent/repos/synapse or C:\agent\repos\synapse
$wt    = Join-Path (Split-Path $main -Parent) "synapse-worktrees\$([Environment]::UserName)"                     # where run worktrees go
$home_ = if ($env:OS_TEST_UI_HOME) { $env:OS_TEST_UI_HOME } else { Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'os-test-ui' }   # %LOCALAPPDATA%\os-test-ui; ~/.local/share/os-test-ui on Linux
```

On Linux: `pwsh`, `python3`, `scripts/stack.sh` for `stack.ps1`, and `OS_TEST_UI_SYNAPSE` set to the clone unless it is at `/agent/repos/synapse` (a cloud agent's).

The Playwright MCP is named `user-playwright` or `plugin-playwright-playwright` depending on how it was installed; use whichever the session lists. If it fails to open Chrome, the machine has none: start it with `--browser msedge` on Windows or `--browser chromium` on Linux (SETUP.md: Cursor).

Shell calls on this machine cost 10 to 60 s each. Batch independent commands, run installs and servers in the background, and read files with the file-read tool.

## Procedure

Budget: about 45 minutes for a plan of about 25 to 30 claims, most of it installs and the first route compile. A counted test costs about 25 s on this machine, so 53 claims x 3 replays plus the base took 60 to 90 minutes and overloaded the engine; see the size rule in step 5. Tick these off in your reply as you go.

```
- [ ] 1. Intake: run folder, PR and ticket snapshot
- [ ] 2. Harness and Playwright preflight (every run; stop on Not ready)
- [ ] 3. PR and base worktrees, installs (background)
- [ ] 4. Backend and states (read-only scouting; seed real data for missing states)
- [ ] 5. Coverage matrix from the diff, claim plan, then freeze
- [ ] 6. Stack up, start fingerprint
- [ ] 7. Specs
- [ ] 8. Run: PR x3, base once
- [ ] 9. Look at the evidence; optional exploration
- [ ] 10. End fingerprint, audit, report
- [ ] 11. Teardown
- [ ] 12. Hand back
```

Each step's detail is in [references/procedure.md](references/procedure.md). Read the whole file before step 1, and the step again before you do it.

## Known limits

- **No production build.** `validateBackendUrl` requires HTTPS in production and local engines are HTTP (brainstorm PV-OQ-13), so runs use `next dev`. Speed is reported only as the exact request diff; timings are not judged.
- **States are found or seeded, never mocked.** There is no state catalog or Project Copy step yet (PV3). Scouting picks an existing project; anything else is seeded on the engine (step 4) or marked impossible.
- **Dash iframes** (job progress bar, AI Services Log) load from another origin and are not covered inside a Synapse page. Websmith dashboards recorded from their own URL are a separate, draft surface: [references/websmith-dashboards.md](references/websmith-dashboards.md).
- **The request log is per page load and partial.** It holds requests that finished before the test ended, compares bodies nowhere, and collapses ids in the base-versus-PR diff (exact paths are used only for "same request repeated").
- **The auditor is v0.** It checks the frozen plan, quotes, replays, the base control, step names, forced-state patterns, and the fingerprint. It cannot tell whether a spec's assertion is meaningful; that is still your job in step 9 and the reviewer's.

## Files

| File | What |
| --- | --- |
| [SETUP.md](SETUP.md) | What a machine needs before the first run, and how to check it |
| [HANDOFF-TEST.md](HANDOFF-TEST.md) | A teammate's first run: getting Synapse, picking a PR, the prompt, what to send back |
| [scripts/check_setup.ps1](scripts/check_setup.ps1) | Read-only readiness check; prints `OK`, `WARN`, or `FAIL` per requirement |
| [scripts/verify_run.py](scripts/verify_run.py) | Run folder, append-only ledger, plan freeze, fingerprint, Run Auditor, report renderer |
| [scripts/stack.ps1](scripts/stack.ps1) | Start and stop one Synapse dev server for a worktree, with dev auth and the local mapping |
| [scripts/stack.sh](scripts/stack.sh) | The same for a Linux cloud VM (tmux, Node 24, injected env cleared); notes in [references/synapse-stack.md](references/synapse-stack.md#linux-cloud-vm-scriptsstacksh) |
| [scripts/harness/](scripts/harness/) | Playwright config and the guard fixture (`support/test.ts`); copied to `$home_\harness` |
| [scripts/mock_xperiflow.py](scripts/mock_xperiflow.py), [routes_template.py](scripts/routes_template.py) | Debugging aid only: a mock-backed claim never freezes or passes. `mock_xperiflow.py` here is the SSRF-fixed canonical copy ([Status](#status-draft)) |
| [feedback.md](feedback.md) | Feedback and hiccups from every run, each item with its status and where it is addressed |
| [references/procedure.md](references/procedure.md) | Steps 1 to 13 in full: intake, harness, worktrees, states, plan, stack, specs, run, evidence, audit, teardown, hand back, posting |
| [references/coverage-matrix.md](references/coverage-matrix.md) | The feature and interaction matrix from the diff, the `coverage` map, PR #107's worked example |
| [references/claim-plan.md](references/claim-plan.md) | `plan.json` format, claim rules, verdicts |
| [references/specs.md](references/specs.md) | Spec conventions, waiting rules, worked example |
| [references/synapse-stack.md](references/synapse-stack.md) | Env, mapping, ports, engines, troubleshooting |
| [references/mock-backend.md](references/mock-backend.md) | Debugging aid only (never counted) |
| [references/websmith-dashboards.md](references/websmith-dashboards.md) | Draft: Websmith (Dash) dashboards as a second surface, URL map pointer, xperiflow PR caveat |
