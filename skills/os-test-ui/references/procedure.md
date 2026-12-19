# os-test-ui procedure, step by step

The detail behind the checklist in [SKILL.md](../SKILL.md#procedure). The guardrails and variables there apply to every step.

### 1. Intake

```powershell
python $skill\scripts\verify_run.py init --repo DataSenseSoftware/synapse --pr <N> --home $home_
```

It prints the run folder (`$run`) and saves `sources/pr.json`, `sources/pr-body.md`, and `sources/pr.diff`. GitHub refuses the diff of a PR over 300 files; `init` then leaves `pr.diff` empty, and after step 3's fetch you write it with `git -C $main diff $base <head> -- src e2e` (also `pr.json`'s `files` stops at 100, so list changed pages with `git diff --name-only`). Read `pr.json`'s file list first, then the diff by file. If the PR names a Jira key (`AIENG-12345`; an old `XF-` key returns 404 on OneStream, so use its AIENG key), fetch it with the Atlassian MCP `getJiraIssue` (`cloudId: onestreamsoftware.atlassian.net` through `user-Atlassian--onestream`, since AIENG Jira moved there 2026-12-11; `responseContentFormat: markdown`) and save the body **verbatim** to `sources/jira-<KEY>.md`. AIENG tickets keep their body in the standard `description` field, so ask for `["summary", "description"]`. If `description` is empty (an older ticket imported from XF), fetch it again with `expand: names` and take the body from the field whose name says description or body, reading its id from that response; never hardcode a `customfield_` id, since the old XF ids are DataSense ids and are not confirmed on OneStream. Expected results may only be quoted from files in `sources/`.

The PR's own "Test plan" or "Manual testing" lines are the best claims: they are what the author meant to check by hand.

**Say now how the media will reach the PR.** When `check_setup.ps1`'s `gh upload` line is a WARN (no `GH_TOKEN` on a cloud VM, or `gh` signed in as the Cursor GitHub App, which can't attach files), tell the user at intake, not at step 13: step 13 publishes the screenshots and clips to the repo's `kyber-media` branch with `kyber_pr_media.py publish`, so images still show inline and each clip shows as a GIF with its MP4 linked under it. Clips that play as videos need the user's PAT as the `GH_TOKEN` secret.

### 2. Harness and Playwright preflight

The Playwright runner lives outside every product repo, so a run never adds a dependency or a file to the PR:

```powershell
if (-not (Test-Path "$home_\harness\node_modules\@playwright\test")) {
  New-Item -ItemType Directory -Force "$home_\harness" | Out-Null
  Copy-Item -Recurse -Force "$skill\scripts\harness\*" "$home_\harness\"
  Copy-Item -Force "$skill\scripts\harness\.npmrc" "$home_\harness\"
}
$preflight = & $skill\scripts\find_preflight.ps1 -Kyber '<kyber>'   # in a Kyber run, the kyber skill folder; otherwise leave '<kyber>' as is
if ($LASTEXITCODE) { $preflight } else { & $preflight -Dir "$home_\harness" -InstallHere }
```

On a Linux cloud VM, find it with `-Shell sh` and run `bash <that path> --dir "$home_/harness" --install-here`. `find_preflight.ps1` looks in `<kyber>`, then a kyber skill beside this one, then the Kyber clone in `~/.kyber/kyber` (`$KYBER_HOME/kyber`), so a team layer's or personal copy of this skill finds it too. When it prints a `FAIL` line, no Kyber is installed where it looked: stop and show the user that line. The preflight installs the harness's pinned `@playwright/test` and Chromium when either is missing (`--with-deps` on Linux when it has root or passwordless sudo), then launches Chromium once. Run it before every run, not only the first: it takes a few seconds when all is in place. When it prints `Not ready`, stop and show the user its `FAIL` line and the reason it gives (no network, no sudo, disk full); never go on without screenshots or report the UI as verified. The first install takes about 2 minutes and downloads a 118 MB headless Chromium. Re-copy the harness files (not `node_modules`) whenever the skill's copies are newer; a stale `support/test.ts` breaks specs. Run folders live in `$home_\harness\runs\`, so specs resolve `@playwright/test` from the harness.

### 3. Worktrees and installs

```powershell
$pr = Get-Content "$run\sources\pr.json" -Raw | ConvertFrom-Json
git -C $main fetch origin $pr.headRefName $pr.baseRefName
$base = git -C $main merge-base $pr.headRefOid "origin/$($pr.baseRefName)"
git -C $main worktree add --detach "$wt\pr-<N>" $pr.headRefOid
git -C $main worktree add --detach "$wt\pr-<N>-base" $base
```

Use the **merge-base**, not the tip of `dev`: it is the code the PR's diff is against. Reuse a worktree that is already at the right commit. Then install both in the background, in parallel (about 5 minutes each):

```powershell
npm ci --userconfig "$main\.npmrc" --no-audit --no-fund    # in each worktree
```

With no `$main\.npmrc` on a cloud agent, write it first with `& $skill\scripts\write_npmrc.ps1 -Path "$main\.npmrc"` (from `AZURE_DEV_OPS_PAT`, else `XPF_PACKAGE_PAT`); when it prints `FAIL`, stop and show the user that line. `E401` or a 404 on `@onestack/*` means the feed credential expired: stop and ask the user to run `npm run npmauth` in the main checkout (or renew the PAT). Do not work around it.

### 4. Backend and states

Find which engine serves `11177` (`docker ps` lists `xperiflow-fastapi` for Docker; otherwise IIS) and scout it **read-only**, straight at the engine (local engines need no token):

```powershell
(Invoke-RestMethod http://localhost:11177/tsf/v1/projects).data.datatable.data | Select-Object ID, Name, LatestStateName, IsDeployed # pragma: allowlist secret
```

For each claim, pick the project and build that put the screen in the state the claim needs, and confirm it with one GET of the data the screen reads (for example `analytics/options?buildinfo_id=<id>` for Forecast Analytics). Each direct call takes 5 to 20 s, so loop over projects in one shell call. `Invoke-RestMethod` throws on a 4xx; wrap it in `try` and read `$_.ErrorDetails.Message`. A project whose call fails naturally is a free live fixture for an error-state claim (PR #107: project 3's options answer "No hierarchies found ..."). Record what you found in `$run\states.md`: project, build, what makes it the right state, and the response you checked. Engine and database facts: [references/synapse-stack.md](synapse-stack.md#which-engine).

**Take names from the engine, not from habit.** A hierarchy, version or option name a spec or a direct call uses comes from the engine's own answer for that build: for Forecast Analytics, `GET /analytics/options?buildinfo_id=<id>` lists the hierarchies, so read the name there rather than assuming `Base` (a pulled cloud project named its hierarchy otherwise, and every call built on `Base` came back empty). Record the name and the call in `states.md`.

**Compare like with like.** When a claim compares an API answer with what the page shows, send the call with the page's settings, not the endpoint's defaults: read each setting off the screen (for example the missing-actuals mode, "Treat as Zero" versus "Drop from calculation", which changes every accuracy number) and put it in the request body, and say in `states.md` which settings the numbers were taken under. A chart's date chips show its first and last bucket, not the window a metric was scored over; take the scored window from the request body or the metric's own label.

Scout for **every state the coverage matrix (step 5) needs**, not only the description's: each cardinality (zero, one, several versions; zero, one, several working challengers; a failing one) and each threshold the code has. When the engine's projects are all alike, confirm it in the database too (read-only, for example onestream_db `SELECT COUNT(*) FROM dbo.PredictionCall` across `FOR_*`) and record the query and result.

If no project is in a state a claim needs (another native frequency, several forecast versions, a long list, a use case, a refused request), **make it real on the engine before the run**, never mock it. Options, cheapest first: an existing simulator (`xperiflow sim submission list`; the Forecast Analytics seed skill lists the PennyBlack, Walmart and DS variants); a local simulator spec for the shape you need (copy a store simulator, change `source_data_schemas` and the prediction dates, pass `create_default_simulator_consumption_groups(include_explanations=False)` because the explanations export fails on weekly and monthly data, and register it in-process from a small launcher that imports the module and patches `get_by_submission_name`); a row seeded in the framework database (a use case linked through `Project.FKUseCaseID`; the Forecast home needs one). Record each in `$run\states.md` with the command and the check that proved it. Engine facts learned this way: the engine supports daily, weekly, monthly and yearly data only (a quarterly source fails at TargetDataLoad with "Data frequency is unrecognized", an hourly one at TargetDataValidation with "Frequency of dataset: h is not supported"), `clean_missing_method=KALMAN` fails on yearly data (use `MEAN`), and a simulator exits 0 even when a stage failed (read `xperiflow system error-log`). **Never take a project database offline or drop one while jobs run**: the engine touches every project database, and one offline database failed three unrelated simulator runs. When the engine truly cannot produce a state (quarterly and hourly data, a 403 without a restricted identity), mark the claim `"backend": "impossible"` with that reason and say so in the report. <!-- pragma: allowlist secret -->

**Seed readable labels.** Every name, label, hierarchy node, option and value you seed or fabricate is a plain word or phrase a reviewer can read in a screenshot, such as `North Region`, `Store 0042`, `Weekly Sales (seed)` or `os-test-ui <run stamp>`. Never use generated or random strings (PR #352's fake stack showed hierarchy labels like `[Qhv%XqlvS`, and the screenshots looked half-baked). Pick the labels before seeding, keep them stable across the PR and base runs so the before and after match, and list them in `states.md`. The same goes for a `routes.py` mock used for debugging ([mock-backend.md](mock-backend.md)).

### 5. Coverage matrix, claim plan, then freeze

First write the **coverage matrix**: every feature and interaction the diff adds, each with the cases that exercise it. Rules and PR #107's worked example: [references/coverage-matrix.md](coverage-matrix.md). In short, from the changed components and hooks:

- every toggle in both states (and back), with the result on screen;
- every tooltip, hover card, and popover the diff adds, hovered, each layout it has;
- every option of a selector the new UI reacts to (for example each analysis granularity);
- data cardinality: zero, one, several, and a failing item, for each thing the UI multiplies (versions, challenger projects, rows past a threshold);
- **every button's tooltip**, hovered, with its text recorded (`tooltips()` in `support/walk.ts`); the report lists buttons with none;
- **every dialog opened** (and for each write, saved and undone, per the Guardrails); job dialogs opened and cancelled;
- **one column filter per table**, not every filter: one popover shows the filter works;
- **every tab and sub-view, settled**: wait for its table rows or its loading status to be gone before the next click or a screenshot (Audit's Target view is a sub-view of the same page);
- **iframe pages and dialogs entered the way a user does** (the top-bar button, not the URL), with clicks inside the iframe through `frameLocator` (Features > Source, AI Activity Center, the events calendar);
- a screenshot per case.

Use the page's own names: read the top bar and dialog titles (for example "AI Activity Center", not the route name `ai-services-log`).

Then write `$run\plan.json` before opening any browser, with the matrix as its `coverage` map. Format, rules, and a worked example: [references/claim-plan.md](claim-plan.md). In short:

- One claim per matrix case and per thing the PR says works, plus one regression claim per directly changed screen. Each claim has a screen (route), a state, steps, expected results, and a **source quote** copied verbatim from `sources/`. No source means `"inferred": true`, and the claim can reach at most Needs human. A case with no source is still written: Needs human with a screenshot is coverage; a missing case is not. <!-- pragma: allowlist secret -->
- Each claim has a control that proves the check can fail: `base-build` (the same spec must fail on the base build at an `expect:` step) or `none` with a reason.
- List what you will not cover in `not_covered` (Dash iframes, other applications, mobile, ...). A state the engine lacks is not a reason to mock: seed it (step 4). A state that cannot be made real at all becomes a claim with `"backend": "impossible"` (reported Blocked, with its reason) and its matrix feature gets `"gap: <why>"`.
- `freeze` refuses a plan with no `coverage`, a feature with no cases, or a claim no feature lists.
- **Size: about 25 to 30 claims per run.** Merge cases that share a screen state into one test with several `expect:` steps and a `shot` each, and put the rest (more options, more cardinalities) in a second run folder if the matrix is bigger. `freeze` does not enforce this; a plan of 50+ claims makes counted runs take over an hour and exhausts the engine (PR #119: 53 claims).

Also write `$run\guard-allowlist.json` **before freeze** (an array of regex strings; it is frozen with the plan and the report prints it). Scout the changed routes once first (step 7's MCP look, `browser_console_messages`) and allowlist the noise that is on every load. Known: every page that embeds a Dash iframe (all Model Build routes, the job progress bar) logs a console error that starts `Framing '...' violates the following Content Security Policy directive`; allowlist `"^Framing .* violates the following Content Security Policy directive"`. A guard failure that is the same on every test means a missing allowlist entry, and the fix is a new run folder, so do this now.

```powershell
python $skill\scripts\verify_run.py freeze --run $run
```

After freeze, `plan.json` and the allowlist never change. A plan that turns out wrong means a new run folder, not an edit.

### 6. Stack up, start fingerprint

Pick two free ports (for example 3310 for the PR, 3311 for the base). Start both servers, each in its own background shell; each call blocks until `/api/health` answers (1 to 3 minutes on a cold `.next`):

```powershell
& $skill\scripts\stack.ps1 up -Name pr   -Worktree "$wt\pr-<N>"      -Port 3310 -Run $run -MainCheckout $main [-Backend http://127.0.0.1:3299]
& $skill\scripts\stack.ps1 up -Name base -Worktree "$wt\pr-<N>-base" -Port 3311 -Run $run -MainCheckout $main [-Backend http://127.0.0.1:3299]
```

`-Backend` defaults to the engine on `11177`.

**Dash iframes render only on `localhost:3000`.** Xperiflow's Dash sets `frame-ancestors` to `localhost:3000` locally, so on 3310 every iframe page (Features > Source, Pipeline Run, Arena, the AI Activity Center dialog, the job tracker) shows "refused to connect". When the plan has an iframe page, run the PR on 3000: if the user's own dev server is there at the PR head (`git -C $main rev-parse HEAD`), ask to use it as `PR_URL` (do not stop or restart it); otherwise ask whether they will free the port. Then:

```powershell
python $skill\scripts\verify_run.py fingerprint --run $run --label start --worktree "pr=$wt\pr-<N>" --worktree "base=$wt\pr-<N>-base" --container xperiflow-fastapi
```

Why `next dev` and not a production build, and what to do when a route 404s or the engine pool runs out: [references/synapse-stack.md](synapse-stack.md).

### 7. Specs

First **look at the PR page once** with the Playwright MCP (`user-playwright`): `browser_navigate` to `$env:PR_URL` plus a claim's route, wait about 20 s (dev auth redirects through `/login`, then the route compiles), `browser_take_screenshot`, then `browser_snapshot` with `depth` 14 or less. That gives you the roles and names to use as locators. It is not evidence, and the expected values still come from the plan.

Write one spec file per screen in `$run\specs\` (for example `overview.spec.ts`). Conventions and a full example: [references/specs.md](specs.md). The rules the auditor depends on:

- Import `test`, `expect`, `openAuthed`, and `shot` from `../../../support/test`, never from `@playwright/test`. The guard fixture then fails a test on any console error, page error, or `/api/xperiflow` 5xx, and logs every proxy request for the diff.
- Test title starts with the claim id: `test('C2: one line per selected version', ...)`.
- Wrap each expected result in `await test.step('expect: <expected result>', ...)`. A failure counts as red only inside an `expect:` step; anywhere else it is "blocked".
- Setup outside `expect:` steps may wait only for things that exist on **both** builds (the layout, a field the base already had). Waiting for the PR's new element in setup makes the base control fail outside an `expect:` step, which the auditor scores Unproven. Write one shared `<screen>Ready(page)` helper for it: [specs.md](specs.md#wait-for-what-both-builds-render).
- Expected values are the plan's, copied. Locators are role or label first (`getByRole`, `getByLabel`, `getByText` with the quoted text).
- Call `shot(page, '<claim>-<what>')` at each moment the reviewer should see, **after the case's outcome is on screen**: the chart after a toggle (not only the toggle), the tooltip open, every requested line drawn and the loading text gone. One screenshot per case at least; one per state for a toggle.
- **A table is loaded when its loading text is gone and the cell the claim is about is visible**, not when the table renders: before the `shot`, wait for every loading label in it to be absent (`gone(page, ['Loading metrics'])`) and then for the target cell itself (`expect(row.getByRole('cell', { name: <expected value> })).toBeVisible()`). A cloud-agent run captured a metrics table that still said "Loading metrics…"; the image proved nothing.
- **Capture only a settled page.** `shot()` waits until every open listbox, menu, dialog and tooltip is visible at opacity 1 and no finite animation is running, then takes the picture with Playwright's `animations: 'disabled'`; it fails with a plain message when the page does not settle within 10 s. After opening a dropdown, pass its listbox so the shot also waits for it to appear: `await shot(page, 'C3-granularity-open', { overlay: page.getByRole('listbox') })`. A listbox that is semi-transparent or overlaps the controls behind it in a screenshot was caught mid-open: fix the wait, never keep the image.

**Page walkthroughs (one video per page).** When the user wants a video of each page, write one test per page from the code's real names (read the components, or have a subagent list each page's buttons, tooltips, dialogs, writes and their undo, tables, and loading labels). Import from `../../../support/walk`: `open()` (the page's `expect:` step, waiting out its loading labels), `step()` (one interaction; a failure is logged to `walk-misses.jsonl`, shown in the report, and the walk goes on), `peekDialog()`, `press()`, `notice()` (the app's own saved message after a write, held and screenshotted; never a reload), `filterOnce()`, `tooltips()`, `frame()`, `beat()`. Anything a click opens stays on screen for `SHOW` (2.5 s) before it closes. A step that misses because the locator was wrong is a spec bug: fix it in the dry run until the counted run has **no misses** except ones you can explain from the data (say so in `states.md`). Write locators from the data the chosen project has (target and event names), not from an earlier run's project.

### 8. Run

```powershell
$env:RUN_DIR = $run; $env:PR_URL = 'http://localhost:3310'; $env:BASE_URL = 'http://localhost:3311'
Push-Location "$home_\harness"
$env:OS_TEST_UI_LABEL = 'pr';   npx playwright test --project=pr --repeat-each=3 --grep "C\d+:"
$env:OS_TEST_UI_LABEL = 'base'; npx playwright test --project=base --grep "<ids with a base-build control, e.g. C1:|C2:>"
Pop-Location
```

Before the counted runs, do **one dry run** of every spec on the PR with `$env:OS_TEST_UI_LABEL = 'dryrun'` (no `--repeat-each`). The auditor never reads that label, so it is the place to fix locator mistakes; a red there that is the PR's fault stays red in the counted run. With many cases (PR #107's follow-up had 19) this saves a wasted 3-replay run.

`--grep "C\d+:"` keeps `findings.spec.ts` out of the claim runs. Write the exact commands to `$run\rerun.txt`. Run each label in its own background shell **without** piping to `Select-Object -Last` (that hides all progress until the end) and read the shell's output file. Against live Docker Xperiflow on `next dev`, PR #107's 7 claims x 3 replays took about 20 minutes on cold servers (the first replay of each test compiles routes) and 7 minutes warm; the 6 base controls took about 7. **Run the PR and the base sequentially, one worker** (the harness default is `workers: 1`; do not raise it). The two projects share one engine, whose SQLAlchemy pool is 5 plus 10 overflow: PR #119's parallel runs exhausted it at about 56 of 159 replays and spoiled both. Between labels (and about every 30 tests) check `docker logs xperiflow-fastapi --tail 20` for `QueuePool limit`; if it is there, stop, and follow [synapse-stack.md](synapse-stack.md#when-the-engine-or-docker-is-unhealthy). A mock that caches engine data (`engine_once` in the template) keeps its own load near zero, but the live pages behind it still hit the engine.

If a whole run was spoiled by the environment (server died, engine pool exhausted), fix the environment, move the spoiled `results\<label>.json` to `results\superseded\`, record why with `verify_run.py note --run $run --text "..."`, and rerun that label. Never move a results file because a claim failed.

If the run exposed a defect in **the skill itself** (harness, guard, auditor) or in **your specs** (a setup step that waits on a PR-only element, so base fails outside an `expect:` step; a race in a request baseline), stop the run, fix it, then start a new run folder (`init`), copy `plan.json`, `states.md`, `routes.py`, `sources\jira-*.md`, and the fixed `specs\` into it, `freeze`, add a `note` naming the old folder and the defect, and repeat from the start fingerprint. The servers can stay up; tear them down later with the `-Run` folder that started them. Re-running only `audit` on an old folder after an auditor fix is fine: it reads the same evidence.

### 9. Look at the evidence; optional exploration

Every claim's first replay also leaves a clip in `$run\evidence\clips\` (see step 13). You cannot play a clip: spot-check the sizes (`Get-ChildItem $run\evidence\clips | Select Name, Length`) and that each counted claim has one for each build it ran on. Then open every PNG in `$run\evidence\` with the file-read tool and check it shows what its claim says. A screenshot that contradicts a passing spec is a finding: say so. A screenshot that shows only the control, a chart still loading, a dropdown caught mid-open (semi-transparent, overlapping the controls behind it), or labels that are random strings, is not evidence of the outcome: fix the spec's wait and retake it, and note the retake in the ledger. For a visual claim, write one plain sentence per image for the human approver.

Before you call something odd a finding, check the data behind it with the same read-only engine query the page sends. In PR #107 the Actuals line was in the legend but drew nothing; the engine had no actuals after the forecast start, so it was an observation ("legend lists a series with no points"), not a bug.

Exploration is optional and boxed to 5 minutes on the changed screen, with the Playwright MCP (`user-playwright`) against `$env:PR_URL`. Read-only: navigate, click non-destructive controls, open and cancel dialogs, scoped snapshots only (never a whole-page snapshot of a large page). `browser_network_requests` with a `filter`, then `browser_network_request` with `part: request-body`, is the quickest way to explain a request-count surprise (PR #107: two identical timeseries bodies for the main project). The MCP saves its own screenshots and logs under `~\.playwright-mcp\`; they are not evidence. Close the MCP browser when done. A lead counts only once it is a spec in `$run\specs\findings.spec.ts` with a title starting `F1:` and replays with the runner:

```powershell
$env:OS_TEST_UI_LABEL = 'findings'; npx playwright test --project=pr --repeat-each=3 findings.spec.ts
```

The auditor reports each finding as reproducible (3 of 3 fail), intermittent, or not reproduced. A finding is not a claim and does not change any claim's verdict.

### 10. End fingerprint, audit, report

```powershell
python $skill\scripts\verify_run.py fingerprint --run $run --label end --worktree "pr=$wt\pr-<N>" --worktree "base=$wt\pr-<N>-base" --container xperiflow-fastapi
python $skill\scripts\verify_run.py audit --run $run
```

`audit` writes `results.json` and `report.md` and prints the report. Verdicts, best to worst: **pass**, **needs-human**, **unproven**, **flaky**, **fail**, **blocked**, **not-run**, **unverified**. What earns each: [references/claim-plan.md](claim-plan.md#verdicts). If a verdict surprises you, read its reasons; fix the cause and rerun only if the cause was the environment (step 8), never by editing the plan.

### 11. Teardown

```powershell
& $skill\scripts\stack.ps1 down -Name pr -Run $run; & $skill\scripts\stack.ps1 down -Name base -Run $run
```

Confirm with `git -C <worktree> status --short` that both worktrees are clean (`.env` and `.env.local` are gitignored). Leave the worktrees for reruns; list them for the user and remove them only when asked (`git -C $main worktree remove <path>`).

### 12. Hand back

Lead with the verdict line, then the claims that are not Pass and why, then the evidence paths (`$run\report.md`, `$run\evidence\`). Then the **coverage table** from `report.md` ("Coverage of what the diff adds"): every feature the diff adds with its cases, results, and which were Blocked as impossible, so a gap is visible without reading the plan. Say what was not covered and why no real data could reach it. If anything is open, list the questions as the guardrail says, each linked to its file. Offer, do not perform, to post the results to the PR.

Then append the run's hiccups to [feedback.md](../feedback.md), one row each, in the format its "How to add feedback" section gives: every setup step that was missing or wrong, every command that failed and what got past it, every question the skill should have answered itself, every run folder restarted and why. A clean run gets one row saying so. Leave `Addressed` as `Open`. Link the file in your reply and tell the user how to send it back (a PR to the Kyber-OneStream layer repo, `bdegrieckonestream/Kyber-OneStream`, or to Ben, who also keeps the canonical copy in `ben-datasense-workflows`). In a Kyber run, also record anything about the run itself with `/kyber feedback`.

### 13. Post to the PR (only when the user asks, in this session)

**In a Kyber run, the `open-pr` playbook's step 5 ("PR media") owns how media reaches the PR.** `kyber_pr_media.py mode --repo <repo>` says `attach` (`gh` is the user: one comment with `gh pr comment <pr> --attach <file>#<alt text> ...`) or `branch` (`gh` is the Cursor GitHub App, as for a cloud worker: `kyber_pr_media.py publish` to the repo's `kyber-media` branch, and its Markdown in the comment, posted with `gh` or the run's PR tool). Never hand the run's PR tool (`ManagePullRequest`) a local file or an `/opt/cursor/artifacts` path, and never post a `cursor.com` link. Follow that step for the posting; steps 1 to 5 below are what this skill adds to it (the comment's contents, clips, and the verification).

Post **one comment**, never a review: no approve, no request changes, no edit of the description. Use `gh` for this, including from a cloud agent; a demo that is only linked from the PR body does not count as posted. A `## UI verification` section in the PR description (qa-ui-mock-screenshots) counts the same as this comment as long as its media is uploaded inline; either one is enough (Ben, 2026-12-12). Requires `gh` **2.99.0 or later**, the release that added `--attach` (tested on 2.102.0); check with `gh --version`. `gh auth login` must be a user identity: GitHub App tokens cannot upload attachments. **Hard rule:** clips go up only through `--attach` below or `kyber_pr_media.py publish`, never as Cursor or local links (see the "Media is embedded from GitHub" guardrail).

1. **View every image before it is posted.** Open each PNG you will attach with the file-read tool (clips can only be checked by size, as in step 9) and confirm it shows what its claim says: the UI settled (no open menu semi-transparent or overlapping what is behind it, no spinner or loading text), readable labels, the right project and build. Retake any image that fails (fix the wait in the spec and rerun that claim, never crop or edit the picture) and note the retake in the ledger. Write one plain sentence per image for the human approver. Do not go on to step 2 until every image has passed.
2. Write `$run\evidence\pr-comment.md`: an "automated, advisory, not a review" line; the verdict line; the claims table; the coverage table (features the diff adds, cases, live or blocked as impossible); each failure and finding with its request or error evidence; for a follow-up run, a link to the earlier comment (`#issuecomment-<id>`); **clips as the primary evidence**, one per claim row (and the base clip next to it for a bug fix), each referenced inline on its own line as `![<what it shows>](./clips/c1-one-line-per-version-pr.webm)`; screenshots after them, secondary, as `![<what it shows>](./C1-legend-pr.png)`; and a collapsed "how it was run / not covered" section (backend, builds and commits, replays, base control, `next dev`). Keep the auditor's verdicts as they are.
3. From `$run\evidence\`, so the relative paths resolve. In `branch` mode, run `kyber_pr_media.py publish --repo DataSenseSoftware/synapse --key pr-<N> --out media.md` with the same files (`file#alt text`), replace the `![](./...)` lines of `pr-comment.md` with its Markdown, and post that; then do step 4's `check`. In `attach` mode:

   ```powershell
   gh pr comment <N> --repo DataSenseSoftware/synapse --body-file pr-comment.md `
     --attach './clips/c1-one-line-per-version-pr.webm' --attach './C1-legend-pr.png#C1 legend'   # one --attach per file, up to 50
   ```

   A file the body references is rewritten to its uploaded URL and keeps the body's alt text; an attached file the body does not reference is appended at the end. Images and videos only: traces stay local because they hold the session cookie.
4. **Verify (mandatory; do not report done before it passes).** Re-fetch the posted comment: `gh api repos/<owner>/<repo>/issues/comments/<id> --jq .body`. Every clip must be a bare `https://github.com/user-attachments/assets/<uuid>` URL on its own line, one per clip, and the body must contain no `](./`, no `.mp4`/`.webm` link, no `cursor.com`, no `/opt/cursor`, and no `<video src=` with a local path. The same call with `-H 'Accept: application/vnd.github.html+json' --jq .body_html` must have one `<video` per clip and one `<img` per image. On a private repo the attachment URL is 404 without a login; judge the rendered `src` in the HTML (it returns 200 `video/mp4`), not the attachment URL. In `branch` mode, `kyber_pr_media.py check --repo <owner>/<repo> --comment <id> --images <images plus clips>` must exit 0 (each clip is a GIF `<img`). If anything fails, fix the comment (re-run with `--attach`, republish, or edit it) and verify again; never leave a broken comment for the user to find. Do not print the HTML `src` values: they carry short-lived signed tokens.
5. **Check the PR body too (mandatory).** `gh api repos/<owner>/<repo>/pulls/<N> --jq .body` must contain no `cursor.com`, no `/opt/cursor`, no `](./`, and no link to an `.mp4`, `.webm` or `.png` standing in for media. If a bot run left one, replace it with the uploaded media or a one-line pointer to the evidence comment, changing only that line, then read it back; if a person wrote it, ask the user. Report done only when the PR page shows the video player and images: one `<video` per clip and one `<img` per image in the comment's or description's `body_html`.

**Media in the PR description** (verified on Synapse PR 261, 2026-11-17): when the user asks for the section in the description instead of, or as well as, a comment, take the bare `https://github.com/user-attachments/assets/<uuid>` URLs from the verified comment's body (`gh api repos/<owner>/<repo>/issues/comments/<id> --jq .body`), append the section after the live body (`gh pr view <N> --json body`) with `gh pr edit <N> --body-file`, and check `gh api repos/<owner>/<repo>/pulls/<N> -H 'Accept: application/vnd.github.html+json' --jq .body_html` for one `<video` per clip and one `<img` per image. Both rendered inline in the description. Never `--edit` over text you did not write: re-read the body, change only your section, read it back, and diff. To avoid duplicate evidence, reduce the comment to a one-line pointer (`gh api -X PATCH repos/<owner>/<repo>/issues/comments/<id> -f body=...`) rather than deleting it.

**Repo-hosted media plays no video.** A `kyber-media` file at `https://github.com/<owner>/<repo>/blob/<sha>/x.png?raw=true` renders as an image, but GitHub strips `<video src>` pointing at a repo, `raw`, or `raw.githubusercontent.com` file, and a bare repo URL stays a link. So `publish` shows each clip as a GIF (an image) and links its MP4; prefer `--attach` when `mode` says `attach`. On a private repo these images load only for people who can read the repo, the same as `user-attachments`. <!-- pragma: allowlist secret -->

**`gh pr comment --attach` and a body file:** a body reference whose file is not also passed with `--attach` is left as a broken local path. Build the `--attach` list from the body's `![](./...)` references and count it against the body (a last line with no trailing newline is easy to drop when reading the list in a shell loop); step 4 above catches it as a remaining `](./`. Fix it with `gh pr comment <N> --edit-last --body-file <posted body> --attach './missing.png'`. Do not print the HTML `src` values (signed tokens, five-minute expiry).

**Clips** (verified on the user's earlier work, 2026-10-15; the rest is untested):

- A **WebM VP9** clip plays inline in a PR comment. The file name is the player's title, so keep `c<N>-<slug>-<project>.webm` (the harness names them so).
- The harness records Playwright's own **VP8** at up to 800 px wide; VP8 inline playback was not tested. For VP9, re-encode with Playwright's bundled ffmpeg (`-c:v libvpx-vp9 -crf 38 -b:v 0`). Only some bundles have VP9: on 2026-11-04 `ffmpeg-1011` had only `libvpx` (VP8) and `ffmpeg-1013` had `libvpx-vp9`; check with `ffmpeg-win64.exe -hide_banner -encoders | Select-String vpx`. That build has no `fps` filter, so take single frames with `-ss <s> -frames:v 1 out.png` to spot-check a clip.
- **Trim the page-load lead-in** (`-ss <seconds before the page shows>` before `-i`). A clip that opens on several seconds of blank page looks broken in the player: on PR #190 a reviewer reported the Assign clip as a "black screen" though frames at 40 s and 90 s showed the full page.
- `--attach './clip.webm#label'` fails with "cannot set alt text on video": attach videos without `#label` (images may keep it).
- **Length and size:** a clip shorter than 8 s cannot show a walk (the PR 261 run's 2 to 4 s clips were test-length videos of a page that was already settled, so a viewer saw one frame). Pace each step with `support/walk.ts`, hold the result, and keep each claim's clip at 8 s or more. Size is rarely the constraint (the PR 261 clips were 70 to 300 KB at 800 px; paced 1440x900 clips of 9 to 19 s were 0.8 to 2.7 MB). 14.6 MB uploaded fine on the enterprise org; keep each clip under **10 MB** as the conservative default. When size or count is the problem, **combine, do not shorten**: concatenate the area's clips into one (`ffmpeg -f concat -safe 0 -i list.txt -c:v libvpx-vp9 -crf 34 -b:v 0 area-<name>.webm`), keep the per-claim order, and name the claims it covers in the comment so each table row points at it.
- `--attach` needs gh 2.99.0 or later and a **user token** (keyring login preferred; an app token cannot upload).
- **H.264 MP4** (2 to 8 MB) also works: `--attach` turned `![alt](./clip.mp4)` into a bare user-attachments URL and GitHub rendered a `<video>` (xperiflow PR 7176, 2026-11-06).
