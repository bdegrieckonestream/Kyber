---
name: os-react-rollover
description: Draft — invoke only when explicitly asked. Rolls a legacy OneStream Workspace dashboard page over to working, verified React in Synapse, in gated stages - intake and scope card; legacy page dossier (requirements.yaml legacy requirements, navigation entry, frame and shared-surface references) from the OneStream Lens (sai lens) and the solution source; blind mock requirements with a clarification log; backend readiness against Xperiflow; reconciliation into consolidated requirements with acceptance criteria; target design and plan (onestack components, State and Event Plan, URL state inside the route project-nav.ts gives); build on a new Synapse branch; verification, QA, and parity evidence; PR preparation with a C# disposition ledger. Works for any OneStream dashboard, framework-based or plain. Use only when the user names os-react-rollover, asks to start or resume a rollover stage, or asks for a legacy page dossier for a rollover.
disable-model-invocation: true
metadata:
  kyber-version: "1"
  origin: personal
---

# OneStream → React rollover

Roll one legacy OneStream Workspace dashboard page over to working, verified React in Synapse, in ten stages with a human gate after each. Every claim cites source, every stage writes into one Rollover Packet, and nothing reaches a shared branch without the user's approval.

## Status: whole workflow DRAFT

- Stage 1's own status is under Stage 1 below. Stages 0 and 2 to 7 ran on Locations (run 01, 2026-10-13 to 14) with gates delegated; its feedback is folded in (2026-10-14). **Run 02, Features > Library** (2026-10-14 to 15): Stages 0 to 8 ran, check-ins through G2, G4 to G7 delegated (G7 with blockers: 44 `R-*` paused on open asks), draft PR [DataSenseSoftware/synapse#160](https://github.com/DataSenseSoftware/synapse/pull/160); its `feedback.md` is folded in (2026-10-15). **Run 03, AI Services Log** (2026-10-15 to 16), the first xperiflow Dash page (`legacy_kind: websmith-dash`): its feedback is folded in (2026-10-16). Stage 9 has never run. Readiness, and what each run changed: [references/stages/readiness.md](references/stages/readiness.md).
- Run in check-ins mode only. Full autonomy (0001 P12) waits until three rollovers finish end to end.

## Before the first run

A machine is ready when `scripts/check_setup.ps1` prints no `FAIL` line; what to install and why is in [SETUP.md](SETUP.md). Lumen (OneStream on `:9000`, Xperiflow on `:11177`) is assumed. If the check fails, stop, show the user its output and the SETUP.md section for each failing line, and do not work around it.

```powershell
& <skill>\scripts\check_setup.ps1
```

At the end of every stage session, append each hiccup **with the skill or its setup** (not with the page) to [feedback.md](feedback.md), in the format its "How to add feedback" section gives, and link the file in your reply. Page-specific findings stay in the packet's `skill-feedback.md`.

## Stages

| Stage | Does | Gate after | File |
| --- | --- | --- | --- |
| 0 Intake | Scope card, packet, worktree and branch | G0 Scope | [stage-0](references/stages/stage-0-intake.md) |
| 1 Legacy dossier | `LR-*` from the Lens and source, blind to the mock | G1 Legacy review | Procedure below; [stage-1](references/stages/stage-1-legacy-dossier.md) |
| 2 Mock requirements | Clarification log, `MR-*`, blind to legacy | G2 Mock review | [stage-2](references/stages/stage-2-mock-requirements.md) |
| 3 Backend readiness | Needs, five readiness checks, placement (provisional) | None; cards go to G4 | [stage-3](references/stages/stage-3-backend-readiness.md) |
| 4 Reconciliation | Consolidated `R-*` with acceptance criteria, Loss Register, asks | G4 Baseline | [stage-4](references/stages/stage-4-reconciliation.md) |
| 5 Design and plan | Final backend plan, State and Event Plan, component map, URL state inside the route `project-nav.ts` gives, screen contract, impl tracker | G5 Plan | [stage-5](references/stages/stage-5-design-and-plan.md) |
| 6 Build | Backend lanes, data layer, UI, tests, blind QA design and authoring, convention loop | G6 Checkpoints | [stage-6](references/stages/stage-6-build.md) |
| 7 Verify and QA | Verifiers, parity, evidence packs, report, batch review, packet clean-up | G7 Completion | [stage-7](references/stages/stage-7-verify-and-qa.md) |
| 8 PR and disposition | C# disposition ledger, PR bodies, publish on approval | G8 Publish | [stage-8](references/stages/stage-8-pr-and-disposition.md) |
| 9 Flywheel | Incidents to lessons; tooling gaps | None | [stage-9](references/stages/stage-9-flywheel.md) |

Gate list, gate card, packet layout, and the `rollover-state.yaml` schema: [references/stages/README.md](references/stages/README.md).

## Start or resume

1. Find the packet: the path the user gives, else `docs/worklog/*-rollover-{page-slug}/` in the rollover worktree. No packet: start at Stage 0.
2. Read `rollover-state.yaml`. Check `pins` against the repos (commits, mock sha256, Synapse base). A changed pin marks every stage approved on the old value `suspect`; tell the user before going on.
3. The next stage is the first one not `approved`, or the one the user names if every stage before it is approved; otherwise say what is missing and stop.
4. If its gate is pending, show the gate card again and wait. Otherwise read the stage file, confirm every input it lists exists, run it, set it `awaiting-gate`, and show the gate card. The card, and every chat message that asks the user for input, ends with **Where to answer**: a link to each file holding open questions, its open ids, and which block the next gate and which can wait ([gate card](references/stages/README.md#gate-card)). In chat, link the absolute path with no `#anchor` and give the lines as text; the links open only when the packet's worktree is a Cursor workspace folder.
5. Append every status change and gate to `log`, then parse the file as YAML ([README](references/stages/README.md#rollover-stateyaml)). Write a gate `approved` only with the user's quoted words from this session.

## Gate rule

- No stage starts until the gate before it is approved. Stages 1 and 2 may run in parallel in separate sessions, each writing only the files it owns ([README](references/stages/README.md#stage-map)).
- **Asks always go to the user, never provisional:** anything P3's decision policy routes to `ask`, and any choice that drops, defers, narrows, or changes the result of a requirement (DC-11d). Pause only the requirements the ask affects.
- **Delegation covers gates, not asks (DC-11d).** When the user delegates approval ("proceed without my approval"), the agent may pass gates for them. It never answers an ask: it flags the ask, pauses only the requirements the ask affects, and goes on with the rest. At G2 a delegated run may take the recommendation only for presentation and dead-control entries. A loss accepted only by delegation blocks G7.
- Exception stops (listed in the README) halt the run and become incidents in `run/incidents.yaml`.

## Guardrails across stages

- **Live OneStream (`localhost:9000`) is allowed read-only once the user consents in this session**, recorded in `rollover-state.yaml` `consent` and never carried over: navigate, read, open a dialog and close it with Cancel, following [references/live-replay.md](references/live-replay.md). **Writes need one consent per named test project** (save, delete, create, import, run or queue a job): Stage 1 replays every action path with it, end to end, and cleans up ([write replay](references/live-replay.md#write-replay-stage-1)). Jobs run only while the xperiflow job caller runs (`xpd caller status|start`); never pass `-Yes` to stop or restart it. Playwright on a local file or on local Synapse is not OneStream.
- **No pushes to OneStream.** No `ods item push` in any stage; a DataFlow lane is handed to the user.
- **Blind by construction.** Stage 1 never opens the mock; it may read the legacy shipped-UI screenshots in the mock folder's `uploads/shipped-ui-screenshots/` by that explicit path, and nothing else there. Stage 2 runs in a fresh subagent given only the named mock files and its stage file, never legacy source, the Lens store, those screenshots, or `LR-*`. The QA author never reads `src/features/<feature>/`; the screen contract is its view of the code. Search with `rg` in the shell and explicit paths, not the Cursor Grep tool.
- **Git.** Synapse work goes on a new branch off `origin/dev` in its own worktree, created at G0; xperiflow work on a new branch off its `dev`. Never switch branches in the user's existing checkouts. Commit locally. Never push, open or update a PR, dispatch a workflow, or merge without the user's approval for that action (G8).
- **Synapse rules from Stage 5 on:** `AGENTS.md`, `.cursor/rules/*.md`, and the `code-review` skill. Browser code reaches xperiflow only through `/api/xperiflow/*`. Never change what an existing xperiflow route means.
- **xperiflow rules:** every xperiflow change follows the 7-layer rule in onestream-python's `py-design-package-architecture` and `xpf-new-fastapi-endpoint`, and its diff is reviewed against them ([Stage 6](references/stages/stage-6-build.md#xperiflow-7-layer-rule)).
- **UI standards from Stage 2 on:** tables, selected rows, filter popovers, toolbar icon buttons, and dead mock controls follow [references/synapse-ui-standards.md](references/synapse-ui-standards.md). Mock < standard < explicit user decision.
- **Decisions come from the packet** (`rollover-state.yaml`, `run/decisions.md`), never from the recommended defaults in `readiness.md`.
- **Packet hygiene.** No scripts in the packet (they belong in this skill's `scripts/`); never run Prettier over it; clean the packet after G7 ([README](references/stages/README.md#packet-hygiene)).
- **No media in git (user rule, 2026-11-24).** Screenshots and videos may sit in the packet while you work, but no image or video file is committed anywhere in the repo, at PR creation or on any push. The packet's `.gitignore` (Stage 0) keeps them out; check the branch diff for media before every commit and push. In the PR they go in the agent store's `media/` folder and are embedded inline in the description as GitHub user-attachments, never as links ([README](references/stages/README.md#no-media-in-git)).
- **Evidence over invention.** Cite file and line, label inferred values, never give a platform-only fact a business purpose, and never delete or weaken a test to get green.

---

# Stage 1: the legacy page dossier

Produce a per-page folder that a later agent can build from without asking the user where anything is: what the legacy page shows, offers, enforces, causes, and handles, how to reach it, which frame it sits in, which shared dialogs it opens or swaps in, and what is still unknown. Every claim cites source.

## Status: DRAFT, unproven

- Trusted only after **three diverse pages each score 0 wrong**, and at least one is a plain dashboard with no AIS framework (candidate: AISDMA, P1 Section 13.5). Until then, treat every output as a draft and say so in `00-page.md`.
- Runs so far, none scored: Project Home (Case 1) by hand; Features > Library (Case 3) and Locations (Case 2) through this skill on 2026-10-13 (`skill-run-01/`, about 78 min each); Features > Library again in rollover run 02 (2026-10-14, a re-run over run 01 with the scripts: about 40 min, 13 shell calls, then three live write replays). Their feedback is folded in; what was deferred is in [readiness](references/stages/readiness.md#stage-1-runs-01-what-was-deferred).
- **Lens CLI prerequisite.** `sai lens index` and every `sai lens` query need the Lens CLI, which is **not in this repo**. It is C# in `DataSenseSoftware/ais-sdk-sensibleai` on branch `feature/sai-lens-v0` (`eng/src/SensibleAI.Eng.Lens` plus the CLI project `eng/src/SensibleAI.Eng.Cli`), **not merged**. Build it with `dotnet build eng/src/SensibleAI.Eng.Cli` (needs .NET 10 and `OS_App_Path`; `prepare_page.py` does this for you) and verify it with `sai lens --help` (`sai.exe` is under `eng/src/SensibleAI.Eng.Cli/bin/Debug/net10.0/`). The clone is found at `$SAI_LENS_REPO`, else `C:\dev\repos\ai-solutions\ais-sdk-sensibleai`. **If it is missing, stop and tell the user; do not fake or hand-write the index.** Full steps: [SETUP.md](SETUP.md#the-lens-cli). Do not bring Lens C# code into this repo.
- Open prerequisites live in the tooling ledger's Status section (see [Design docs](#design-docs)). Read it before a run; it changes.

## When to use

- The user explicitly invokes this skill for one legacy page (or one sub-page, view, dialog, or page frame) of a OneStream Workspace solution.
- The output feeds Stage 3a of the rollover workflow (legacy requirements, blind to the mock).

**Do not use** to write mock requirements, reconcile with a mock, design or build the React page, or drive a live OneStream without consent. Those are later phases.

## Inputs

`scripts/prepare_page.py` resolves and records everything in this table except the target and the output folder; ask the user only for those if they are not given. Details: [references/lens-and-scripts.md](references/lens-and-scripts.md).

| Input | Where it comes from |
| --- | --- |
| Target | The user's request: an FSLT page-definition type (a page or sub-page) or a root dashboard. Given only a page name, prepare stops and lists the page definitions with that name or heading |
| Solution, frameworks, XBR repos | Defaults: the clean detached `origin/dev` worktrees `ais-for-worktrees/dev-lens`, `ais-frameworks-worktrees/dev-lens`, `xperiflow-business-rules-worktrees/dev-lens`. Never a main checkout. Other solutions: `--solution-repo`, `--project`, `--config`, `--code`, `--xbr-repo none` |
| Lens store | The **shared read-only store** for the commit set, `%LOCALAPPDATA%\sai\lens\shared\<solution12>-<frameworks8>-<xbr8>\`, found or built once by prepare; a dirty input gets a private store |
| Output folder | User-named, else `<synapse>/docs/worklog/{YYYY-MM-DD}-rollover-{page-slug}/evidence/legacy/`; for a P1 POC case, `<case folder>/skill-run-NN/` |
| Existing evidence | Screenshots, runtime notes, and worked nav entries already on disk. From a case brief read only the headings and the legacy sections by range; skip target rows (route, mock). When two files disagree, compare their timestamps and scope before using either, and record the resolution in `ledger.md` |

## Output package

```
<output folder>/
  00-page.md                 identity, Layers, Frame, Shared surfaces, sources and commits, run log, DRAFT banner (prefilled)
  requirements.yaml          source of truth: header, vocabularies, coverage, constraints, unknowns, LRs (drafted, then filled)
  01-legacy-requirements.md  rendered by scripts/render_and_check.py; never edited by hand
  self-check.txt             that script's result, plus the manual checks noted in 00-page.md
  02-optimal-context.md      dossier sizes and own ranges (prefilled); the agent adds reads outside them
  03-navigation.md           the nav-map entry in the user's columns, preconditions, steps, variants, live replay record
  nav-map-entry.yaml         the same entry in nav-map/v0 shape (stub drafted)
  surface-refs.yaml          the frame reference and one surface_ref per shared surface (stub drafted)
  lens-runs/run-NN/          prepare-summary.md, dossier-index.md, README.md, prepare.json, every Lens output, extracts, scans; json/ is git-ignored
  ledger.md                  findings and Lens gaps, for the P1 tooling ledger
  skill-feedback.md          while the skill is DRAFT: where the skill failed, with a proposed fix (bullets)
  screenshots/               only from a consented live replay
```

Formats: [requirements-v0-format.md](references/requirements-v0-format.md) (LRs, confidence, coverage, unknowns, evidence, drafts), [navigation-and-surfaces.md](references/navigation-and-surfaces.md) (nav entry, guards, frame, surface_ref).

## How to work (runtime rules)

- **Shell calls cost 10 to 40 s each** on Windows PowerShell 5.1 before doing anything. Budget: **20 or fewer for the whole stage** (prepare 1, validator 3 to 6, a few batched `rg`, final git check). Put independent commands in one call.
- **Read files with the file-read tool** (offset and limit), never `Get-Content` in the shell. Read `prepare-summary.md` first, then only the ranges it lists.
- **Batch searches**: one shell call with several `rg -n -F -e ... -e ...` and explicit paths; most searches the procedure needs are already in `09-source-scan.txt` and `10-references.txt`.
- **Little narration**: one short line per step; no planning essays, no restating file contents. Generated text is the largest cost.
- **Fast model for mechanical work** when the harness lets you pick a subagent model: the validator fix loop for mechanical problem codes (missing literal, `reason`, citation lines) and the bookkeeping docs. Keep layers, LR statements, shared-surface calls, navigation, and unknowns on the main model.
- **Never** call `eng\sai.ps1` (it rebuilds, 34 to 71 s per call) or write `latest.txt`; prepare calls `sai.exe` and saves and restores `latest.txt` around any index.

## Procedure

**Step 0, prepare (one shell call):**

```powershell
python <skill>\scripts\prepare_page.py --page <PageDefinition type or root dashboard> --out <output folder>
```

For `legacy_kind: websmith-dash` (an xperiflow Dash page), prepare does not apply: follow [Websmith (Dash) page](#websmith-dash-page) instead of steps 0 to 7.

It checks the three checkouts, finds or builds the shared store and the per-solution facts, runs every Lens query (find; coverage for the page, each sub-page, and a sub-page's parent and siblings; page dossier per page and sub-page; slots; traces of grids, BI Viewers, and multi-binding controls), indexes each dossier, runs the store extract, XML literals, BI Viewer decode, the source scan, and the reference search, prefills `00-page.md` and `02-optimal-context.md`, and drafts `requirements.yaml`, `surface-refs.yaml`, and `nav-map-entry.yaml`. About 1 minute per page once the store and facts exist for the commit set; the first page on a new commit set adds the index (about 5 min) and the facts (about 3 min). If it fails, read its traceback, fix the argument, and re-run; do not fall back to hand queries. If the error says the Lens CLI is missing (no `ais-sdk-sensibleai` clone on `feature/sai-lens-v0`, no `OS_App_Path`, failed build), stop and tell the user ([SETUP.md](SETUP.md#the-lens-cli)); never fake the index.

The checklist is already in `00-page.md`; tick it there as you go.

```
- [ ] 1. Resolve page identity
- [ ] 2. Detect layers
- [ ] 3. Check coverage first (page and each sub-page)
- [ ] 4. Read the dossier in recipe order
- [ ] 5. Reference the frame and shared surfaces; do not trace them
- [ ] 6. Trace the page's own handlers; read its view-model whole; source-only pass
- [ ] 7. Resolve navigation; write the nav-map entry
- [ ] 8. Fill the LR stubs and add the source-only LRs in requirements.yaml
- [ ] 9. Record unknowns, corrections, coverage; render; self-check
- [ ] 10. Record findings in ledger.md and skill-feedback.md
```

### 1. Resolve page identity

The summary's Identity section gives the page id (FSLT location from the factories' `LeftNavigationBarButton` arguments and `page_number`), sub-pages, root dashboards, and page folder. Confirm them against the cited lines. A non-FSLT page is `<workspace>:<root dashboard>` plus the slot values that select the view. `sai lens find` matches **names only**; for visible text use `visible-text.tsv` in the solution facts (prepare looks up the page's names and every `--text` you pass).

### 2. Detect layers

Platform core always applies. The summary lists structural candidates per adapter (`fsl`, `fslt`, `fdf`, `xbr`) from the page folder and the handler files its own bindings reach. Confirm each: the solution implements `IPageDefinition` (fslt), calls FSL builder types (fsl), DialogFlow types (fdf), or Xperiflow client types (xbr). **Never decide from a name prefix.** Record the scope with the evidence (FDF is used elsewhere in FOR), the code language, and where handlers live. Fill the Layers block in `00-page.md`, then the `layers` entries in `requirements.yaml` (remove each `draft: true`).

### 3. Check coverage first

The summary's coverage table has the page, each sub-page, and (for a sub-page target) the parent and siblings: a parent FSLT query can see 0 bindings or omit sub-page bindings and slots (ledger row 46). Matched bindings below about 90%, unmatched joins, or `write_value_runtime` unknowns mean holes. Prepare lists only **page-owned holes** (naming the page folder or an own component); holes in the frame and shared surfaces are not page gaps. Write a hole as an unknown only when it changes what the user sees; set `status: resolved` with a `resolution` when a later step answers it.

### 4. Read the dossier in recipe order — never load it whole

Read the ranges under "Read next" in `prepare-summary.md` (per-section detail in `dossier-index.md`): Coverage, Q1, Page load, Q2 of each dossier; then the page-owned rows of Q3, Q4, Q7, Q9, Q10. Rows present on most pages of the FSLT section (frame chrome, shared preludes) are left out of the ranges. Then `06-page-own-facts.txt` (own components with text, tooltips, UI actions, dialogs, host counts; Q1 has no text column), `07-xml-literals.txt` (captions, grid formats, save and navigation attributes), and `08-biviewer.txt`. Skip `--json`, View states (unless a dialog-order question comes up), and Q8. Read a `05-trace-*` file only when Q3 is unclear; some are 0.2 MB. Map existing screenshots to the visible controls. Query limits: [lens-and-scripts.md](references/lens-and-scripts.md#what-the-queries-miss-and-what-to-do).

### 5. Reference the frame and shared surfaces — do not trace them

- **Frame (user decision, 2026-10-13).** If the page renders inside a frame (an FSLT section's layout, or a dashboard that hosts the page), keep the drafted `frame:` reference in `surface-refs.yaml` and its one `shows` LR with `boundary.scope: frame`. The summary lists the frame dialogs (opened by chrome or framework-copy controls); they and the frame's controls are not page LRs or coverage. The page's own settings of the frame are the reference's `host_configuration`.
- **Shared surfaces.** The summary lists every dialog and swapped-in dashboard with its host families (`dialog-hosts.md`): **shared** when another page family hosts it, it comes from a framework or another solution (by source repo or `is_framework_copy`, never by name), or it belongs to another case. Fill each drafted `surface_ref` (`entry`, opened_by, display, inputs including host configuration, guards, after_close, extension_hooks, host_lr, dossier, evidence, confidence) and stop. A surface only this page uses stays a view state; with one page family hosting it, `shared: unknown (one page indexed)` unless another signal holds. A [known shared surface](references/navigation-and-surfaces.md#known-shared-surfaces) (the xperiflow Dash job tracker a page shows after queuing a job) is shared by definition: record how the page opens it and the URL it builds, and stop.

Contract and the frame package: [navigation-and-surfaces.md](references/navigation-and-surfaces.md#shared-surfaces).

### 6. Trace the page's own handlers; then the source-only pass (mandatory)

For each kept action, follow binding → handler → effects (slot and parameter writes, backend calls, SQL, jobs, dialog launches, navigation overrides, user messages, table shaping), with guards; Q3 ranges already hold them. Then **read the page's view-model, page definitions, and helper classes whole** and work through `09-source-scan.txt`.

**Source-only pass.** Before filling any stub, list every behavior the Lens facts do not carry: message boxes (`ShowMessageBox` + `Message`), `StopUIAction`, session state, defaults and default selection, empty and error branches, role or accessibility variants, constant message sets behind a runtime message, platform chrome inside a component (grid header menus, BI Viewer toolbars), table-editor saves, BI Viewer content, cross-page writes. Each becomes its own LR with `found_by: manual` evidence; no stub exists for them. In the two test runs the stubs covered 52 to 70% of the final LRs; the rest were these. Record the count in `00-page.md` ("source-only LRs: N").

**Fallback to text search** where the Lens cannot route: named business-rule bindings (`unroutable`), VB.NET rules, data-management tasks (dropped silently), single-file `ApplicationWorkspaces.xml` extracts, anything `not_indexed`. Parse the task string by its task type, find the rule or assembly service, then search the function and option literals inside it ([platform-fallback.md](references/platform-fallback.md)). Mark each such fact `found_by: manual` and record each gap as an unknown with a reason.

### 7. Resolve navigation

Start from the summary's navigation chain and `navigation.md` in the solution facts (FSLT tree, each level's guards, and the navigation type that runs them; all `static`), or the solution's `nav-map.yaml` if one exists. **Re-verify every guard citation in source.** A worked entry in another document: reuse it after the same re-verification.

- **With `fslt`:** `Type=Section`, `InnerOption`, and `Page` each run only their own level's guards. A guard reached only from a non-FSLT function (callers listed at the end of `navigation.md`; references in `10-references.txt`) goes under `legacy_paths` with an unknown on reachability.
- **Platform path:** start from the dashboard profiles (`navigation.md`), then UI actions, navigation actions, and embedded-dashboard swaps from the root dashboard; read the handler of any step that runs a task.

Keep preconditions separate from steps, give each failed precondition its outcome (blocked, redirected, variant), and mark conditional and optional steps. Fill `nav-map-entry.yaml` and write `03-navigation.md` ([navigation-and-surfaces.md](references/navigation-and-surfaces.md)). A live replay of a OneStream page comes **last** (a Dash page's read-only sweep comes first; [below](#websmith-dash-page)): only after `requirements.yaml` passes the final self-check, with the user's consent in this session, following [live-replay.md](references/live-replay.md) exactly. Read-only, it is optional and time-boxed to 5 minutes. With a named test project, it is the [write replay](references/live-replay.md#write-replay-stage-1) in its own subagent: every Save, Delete, and job path end to end, then cleanup, all before G1.

### 8. Fill the stubs; add the source-only LRs

`requirements.yaml` is drafted from the Lens facts, **not** from an FR or prose summary (FRs dropped Lens-found behavior in Case 1, ledger row 53). Each stub has `draft: true` and a `TODO(draft)` statement that says which fact it came from. For each stub: confirm it, rewrite the key with the legacy side's own nouns, write the EARS statement, states from `state_vocabulary`, `given` ids from `given_vocabulary`, literals for every quoted UI string, notes, quirk, confidence; then remove `draft: true`. **Delete** a stub that is not page behavior; **split** one that holds two behaviors. Add the source-only LRs from step 6. Rename the seeded states and givens by their visible condition. Preconditions and variants from step 7 become `given` ids and states; a role or data condition that changes the view is a visible state plus a `given`. A write to another page's state is a hidden `causes` naming the reader; another page reusing this page's data is a constraint. An offered surface gets exactly one `offers` LR with a `boundary`; a swapped-in surface one `enforces`, `shows`, or `handles` LR; the frame one `shows` LR. Work in batches of about ten LRs and run `python <skill>\scripts\render_and_check.py <output folder> --partial --check-only` after each batch. Format: [requirements-v0-format.md](references/requirements-v0-format.md).

### 9. Record unknowns, corrections, coverage; render; self-check

- `unknowns:` every gap from steps 3, 6, and 7, with its reason code, `affects`, and `status`. An LR whose statement rests on an open unknown lists it in `unknowns` and is `inferred`; a question next to the behavior goes in `related_unknowns` and does not change confidence.
- `corrects:` on any LR whose evidence contradicts an upstream document (brief, earlier requirements, a nav entry).
- `coverage:` the P3 inventories, page-scoped, hand-checked against the seeded counts (prepare counts own components and handlers; you map them), with the counting rules in the format reference; frame controls and shared surfaces are not page gaps.
- Run `python <skill>\scripts\render_and_check.py <output folder>` (final mode). It fails on any `draft: true`, any `TODO(draft)` or `TODO(agent)` left in the YAML files, `00-page.md`, or `02-optimal-context.md`, and on a citation whose file or lines do not exist. Fix and re-run until it passes, then do the manual checks and note them in `00-page.md`.
- **Formatting literals, by hand.** The script checks that a citation resolves, not that the quoted value matches the cited line. For every formatting literal (a number or percent format, a duration or date format, a never-started or empty placeholder, a scale factor, a nothing-found message, a cut-off rule), the evidence `fact` quotes the source expression verbatim, and you compare it with the cited line. In run 03 the Stage 4 skeptic found six wrong ones the self-check passed: a Python float `50.0%` written as two decimals, multi-day durations, the `00:00:00` tooltip, telemetry times 100, four nothing-found messages, and a per-name active-server cut.

### 10. Record findings

Write `ledger.md`: what the Lens missed or got wrong, each as a candidate row for the P1 tooling ledger (finding, change needed). While the skill is DRAFT, also write `skill-feedback.md` as short bullets: each place the skill or a script was wrong, unclear, or missing a step, with a proposed fix. Finish `00-page.md` (status, run log rows for your own steps, manual checks) and `02-optimal-context.md` (reads outside the recommended ranges, or "none"). Do not edit Lens code or the skill as part of a run.

### Websmith (Dash) page

For `legacy_kind: websmith-dash`: the legacy page is an xperiflow Dash page served by the engine (`localhost:11177/dash/<route>`), not a OneStream dashboard. No Lens store, `prepare_page.py`, or FSLT applies; the P2 Websmith Reader design (`p02-websmith-reader/`) is the method, done by hand. Write the same package into the same output folder (no `lens-runs/`; `surface-refs.yaml` only if the page opens a shared surface), and record this read order in `02-optimal-context.md`:

1. **Static read.** The Dash app module that registers the route, its layout, every callback, and the services and repositories the callbacks call, with file and line.
2. **Callback inventory.** Fetch `GET <engine>/dash/_dash-dependencies` (read-only) and check it against the page source both ways: every registered callback found in source, every source callback registered. Each callback's inputs, outputs, and state become the coverage inventory of interactive elements and handlers.
3. **Callback-to-repository walk.** For each callback: callback, service call, repository or SQL, with citations. These are the backend operations (`BO-n`).
4. **Live sweep, before writing any LR.** A read-only Playwright sweep of the page per state (each control value, empty, error, any time axis), as numbered lines in `capture/live-sweep.md`, cited by line under a `live` source ([format](references/requirements-v0-format.md#runtime-notes)). For a Dash page this is primary evidence: in run 03 the frozen time axis was found only there. Pace requests on the shared engine ([local-run.md](references/local-run.md#which-engine-is-on-11177)); no control that writes (queue, create, delete) without the user's approval for that write.
5. **Navigation.** The nav-map entry in its [Dash shape](references/navigation-and-surfaces.md#dash-pages-websmith-dash).
6. **LRs** in the same format, step 8 on, leaving out the Lens-only fields (no `found_by: lens`, no `lens-fact` in `derived_from`). `layers.adapters` names what the page uses (`websmith`, `dash-gantt`); every LR is `surface: dashboard`, with a header note that the whole page is Dash content (`embedded-web` is for web content inside a OneStream page). A read-only page has no `causes` LRs and no hidden pairs; say so on the G1 card.

Then steps 9 and 10 as written.

## Guardrails

- **Never drive a live OneStream without the user's consent in this session**, and then only read-only, or the approved write plan on the named test project, per [live-replay.md](references/live-replay.md): no whole-page accessibility snapshot or text search (`browser_snapshot`, `browser_find`) on a OneStream page; they froze the browser. No HTTP calls to `localhost:9000` or any OneStream server outside that procedure. No `ods item push`.
- **Leave shared state alone.** Lens indexing is read-only on the input repos. Never write into a shared store (its files are read-only; prepare builds a missing one in a temporary folder and renames it). Never change `latest.txt`; prepare saves and restores its bytes. Never switch branches in the user's checkouts.
- **Stay blind to the target mock.** Do not open mock exports (`*.dc.html`, onestack exports, the `SensibleAI Forecast Onestack Theme vCFH` and `SensibleAI Forecast vCFH` folders except the shipped-UI screenshots by explicit path), mock dossiers, `MR-*` documents, or a case brief's target rows. Search with `rg` in the shell and explicit paths; Cursor's Grep tool can ignore the path and search every workspace root, mock folders included (ledger row 58).
- **Never invent business purpose for platform-only facts.** With no adapter, a backend call reads "rule `X`, function `Y`" or "data-management sequence `S` (queued)" and the LR is `naming: structural`.
- **Label inferred values.** Anything concluded from absence of code or from a name is `confidence: inferred` with the reason in `notes`.
- **No naming conventions.** Layers, shared surfaces, and ownership come from structure (types, source repo, content hash), never from component, dashboard, or parameter name prefixes.
- **Stubs are leads, not findings.** A stub that survives unedited fails the self-check; a behavior with no stub still needs an LR.

## Known limits (Lens v0)

- **Dossier size.** Effects repeat per action (ledger row 42); view states stop at 200 (row 43); frame chrome fills FSLT dossiers. The dossier index and the frame reference are the workarounds.
- **No visible text** in `find` or Q1, and **not effects**: message boxes, UI-action stops, session state, most `BRApi`, BI Viewer content. `visible-text.tsv`, the store extract, the source scan, and the source-only pass work around them.
- **Parent FSLT page queries miss sub-pages**; prepare queries each sub-page.
- **`index --out` still rewrites `latest.txt`**; `page --json` can emit invalid JSON (unescaped quotes; prepare repairs it) and returns nothing for page definitions without a resolvable dashboard. Which XBR commit FOR expects is unknown; see [lens-and-scripts.md](references/lens-and-scripts.md).
- **AIS coupling.** The frameworks repo is required; default projects and recognition rules are FOR's; Q4 lists only Xperiflow calls (rows 35, 40, 52, 55; P1 Section 13.7).
- **Hand work:** guard reachability (row 50), page-scoped coverage mapping and named states (row 54), frame packages (none built yet).
- **Runtime-only behavior** (Web Content iframe content, runtime message text, `write_value_runtime` values) needs screenshots on disk or a consented live replay; otherwise it stays an unknown.
- **Packet layout.** 0001 Section 8.1 puts legacy requirements under `brainstorming/`; this skill keeps the whole package in `evidence/legacy/` ([README](references/stages/README.md#packet-layout)).

## Design docs

All in the synapse repo (`C:/dev/repos/ai-xperiflow/synapse`) on branch `ben-drew/react-rollover-brainstorm` (not `dev`), under `docs/worklog/2026-10-08-dashboard-rollover-agent/brainstorming/`. Read them with `git -C <synapse> show origin/ben-drew/react-rollover-brainstorm:<path>`, never by switching the user's checkout ([SETUP.md](SETUP.md#design-docs)):

- `0001-dashboard-rollover-agent-workflow.md` — the workflow; this skill is Stage 1 (legacy side) and Stage 3a.
- `0001-problem-solutions/p01-onestream-lens/p01-poc-tooling-ledger.md` — Status, skill readiness, rows 35, 40, 42 to 60 and later.
- `0001-problem-solutions/p01-onestream-lens/p01-phase1-runtime-profile.md` — where the 78 minutes went; the speedups the scripts implement.
- `0001-problem-solutions/p01-onestream-lens/p01-onestream-comprehension-tooling-onestream-lens.md` — Section 12 (navigation map), Section 13 (any dashboard, layers, platform fallback), Section 14 (shared surfaces and the frame).
- `0001-problem-solutions/p01-onestream-lens/p01-poc-case-1-project-home/04-legacy-requirements-p3.md` — 93 worked LRs, the misfit log, the 25 v0 decisions.
- `0001-problem-solutions/p01-onestream-lens/p01-poc-case-3-feature-library/skill-run-01/` and `p01-poc-case-2-locations/skill-run-01/` — the first two runs: worked packages, `ledger.md`, `skill-feedback.md`.
- `0001-problem-solutions/p03-consolidated-requirements/p03-requirements-synthesis-consolidated-requirements.md` — LR anatomy, key grammar, kinds, coverage, validator.
- Lens usage: `eng/src/SensibleAI.Eng.Lens/README.md` in `ais-sdk-sensibleai` on `feature/sai-lens-v0` (not in this repo).
- Stages 0 and 2 to 9 cite their sources in each stage file; the full list is in [references/stages/README.md](references/stages/README.md#sources).
