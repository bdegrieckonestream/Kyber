# Stage 0: Intake and scope

**0001:** Stage 0 (P0, DC-1, P12). **Readiness:** draft-able with known gaps (no Rollover Atlas; the scope card is hand-built).

## Purpose

Turn the user's phrase into one confirmed unit of work: a dashboard and the views in scope, every source pinned to a commit, the mock source, the run mode, and a place to work. Nothing downstream asks the user where anything is.

## Inputs

- The user's request (a page name, an FSLT location, a root dashboard, or a Synapse route).
- Synapse: `src/features/forecast-project-layout/project-nav.ts` (`MODEL_BUILD_NAV`, `UTILIZATION_NAV`), `src/app/(ui)/[application]/forecast/**/page.tsx`.
- Solution repo and frameworks repo (`$env:AIS_Path_FOR`, `$env:AIS_Path_Frameworks`), and the Lens store if indexed.
- Existing evidence: P1 POC case folders, earlier packets for the same page.

## Procedure

1. **Resolve identity and `legacy_kind`.** Use `sai lens find <name>` and the page-definition tree (or `<workspace>:<root dashboard>` for a plain dashboard), plus the Synapse nav entry. More than one candidate: ask the user, listing each with its location and route (0001 Section 2.1). Default unit is the dashboard with its views (DC-1); the user may narrow it to one view. Set `legacy_kind` in `rollover-state.yaml`: `onestream` for a OneStream Workspace dashboard, `websmith-dash` for an xperiflow Dash page (a `/dash/...` route on the engine, for example `XPF-DASH:/ai-services-log`). A Dash page's identity is its route and the Dash app module that registers it (found with `rg` over the xperiflow Websmith source); `sai lens` does not cover it.
2. **Find the Synapse target in the project layout; do not choose one.** Routes are owned by `src/features/forecast-project-layout/project-nav.ts`: find the page's entry in `MODEL_BUILD_NAV` or `UTILIZATION_NAV` (section id, page id, label) and its `page.tsx` at `src/app/(ui)/[application]/forecast/projects/[projectId]/{model-build/[buildinfoId] | utilization}/{section}/{page}/`. Record the entry's file and line, and whether `page.tsx` is a `PagePlaceholder`. Legacy sub-pages and views live inside that one route. If no nav entry matches the legacy page, stop and ask; never add a nav entry or route on your own. A page that is not a project page (an application-level page such as those under `forecast/analytics/`) may take a route outside `project-nav.ts` only when the user approves that route as a G0 answer; record it in `target` with the user's words, and say on the scope card whether a `page.tsx` exists or the route is new.
3. **Pin sources.** `git rev-parse HEAD` and dirty flag for the solution, frameworks, XBR, xperiflow, and Synapse `origin/dev`. Prefer detached `origin/dev` worktrees for read-only repos.
4. **Record the mock source.** Prefer an onestack-themed export. Default for Forecast pages: `<mock folder>\SensibleAI Forecast v3 OneStack.dc.html`, where `<mock folder>` is `$env:ROLLOVER_MOCK_DIR` when set, else `$env:USERPROFILE\Downloads\SensibleAI Forecast Onestack Theme vCFH` ([SETUP.md](../../SETUP.md#the-mock-folder)), plus any standalone screen file for this page (for Locations, `location-map.html`). It supersedes the Aether `SensibleAI Forecast v2.dc.html` (in both that folder and the older `SensibleAI Forecast vCFH` folder), which is used only when no onestack export covers the page ([stage 2](stage-2-mock-requirements.md#the-mock-source-updated-2026-10-14)). "No mock" (P3-OQ-8) only if the user says so. Record each file's path and `Get-FileHash -Algorithm SHA256` only. **Do not open or search the mock in this stage**: the same session may go on to Stage 1, which must be blind. The folder's `uploads/shipped-ui-screenshots/` are legacy evidence, not mock (see the Stage 1 file).
5. **Propose the workspace.** A new Synapse worktree and branch off `origin/dev`:
   - **Path:** a sibling of the `xperiflow` checkout, for example `C:\dev\repos\ai-xperiflow\synapse-rollover-<page-slug>`. `npm run sync:spec` reads `../xperiflow/xperiflow/source/...`, so a worktree under `synapse-worktrees\<name>\` breaks it.
   - **Command:** `git worktree add --no-track -b <branch> <path> origin/dev`. Without `--no-track` the upstream is `origin/dev`, and a bare `git push` under `push.default=upstream` would target `dev`.
   - **Branch:** `<user>/<XF-key>-rollover-<page-slug>` to match existing rollover branches; with no key yet, `<user>/rollover-<page-slug>`, renamed at G8 if the PR needs the key.
   - Never switch branches in the user's existing checkouts.
6. **Run mode and stop points.** Check-ins (only mode while DRAFT); default stops after every stage and every build milestone. **Live OneStream and the test project:** ask, as G0 questions, read-only consent for `localhost:9000`, and the environment, application, project, and build Stage 1 may write on to replay Save, Delete, and job paths, with write consent for that project ([live-replay.md](../live-replay.md#write-replay-stage-1)). If the page queues jobs, note whether the xperiflow job caller is up (`xpd caller status`).
7. **Create the worktree and packet before G0.** The scope card needs a home. Both are local and reversible (`git worktree remove`, `git branch -D` if G0 says stop). Scaffold `.gitignore` (image and video types, [README](README.md#no-media-in-git)), `index.md`, `rollover-state.yaml`, `scope.md`, `run/decisions.md`, `run/checkpoints.md`, `run/incidents.yaml`, and fill `pins`. Then ask the user to add the new worktree to the Cursor workspace (File > Add Folder to Workspace) before showing the G0 card, or open the card's files with `cursor -r <path>`: chat links to files outside a workspace folder do nothing (AI Services Log run 03, [gate card](README.md#gate-card)).
8. **Keep the packet out of lint.** In the worktree's `eslint.config.mjs` ignores, add the packet's `evidence/legacy/lens-runs/` (it holds copied Lens tool scripts) with a one-line reason, add the same path to `.prettierignore` (`format:check` fails on prepare's JSON; run 02's baseline was red until clean-up), and commit both with the packet. Helper scripts written during the run belong in the skill's `scripts/`, not in the packet. The clean-up after G7 deletes the Lens runs and removes this ignore ([README](README.md#packet-hygiene)).
9. **Write the scope card** (`scope.md`, template below) and show it as the G0 gate card. **On G0 approval,** record G0.

## Scope card (`scope.md`)

```markdown
# Scope: {page name} ({page id})
| Item | Value |
| --- | --- |
| Request | "{user's words}" |
| Unit | dashboard {root} with views {list} / one view {name} |
| Legacy location | `legacy_kind`: onestream / websmith-dash; FSLT {s.io.p.sp} / {workspace}:{root dashboard}; definition class / Dash route and app module |
| Page id and key prefix | `page_id: {id}`, `key_prefix: {noun}` (Stages 1 and 2 both use these; Stage 2 reads them only from here) |
| Layers seen so far | platform; adapters (confirmed in Stage 1) |
| Embedded web content | {Websmith routes or none} |
| Shared surfaces known | {list, or "found in Stage 1"} |
| Synapse target | `project-nav.ts` entry {nav}.{section}.{page} ({file:line}), or a route outside it approved at G0 ("{user's words}"); route {path}; placeholder: yes/no/new route; legacy views kept inside this route |
| Sources | {repo@commit (dirty)} per repo |
| Mock | {files, sha256 each; onestack v3} / {Aether v2 fallback, layout and behavior intent only} / no mock |
| Run mode / stop points | check-ins / {list} |
| Workspace | worktree {path}; branch {name} off origin/dev@{sha}; packet {path} |
| Jira | {XF-n or none yet} |
| Live UIs | one row per consent this session (live OneStream, a local React OneStream UI): target, URL, read-only; never carried over |
| Test project for writes | env / application / project / build, with the user's write consent; or none (Stage 1 then leaves write-only paths as unknowns) |
```

## Outputs

`scope.md`, `rollover-state.yaml`, `index.md`, `run/` files, the lint ignore, the worktree and branch (local only). A stage produced outside the packet (for example Stage 2 finished in a P1 case folder) gets `produced_in: <path>` on its `stages` entry and is copied in after its gate.

## Gate G0

The user approves the scope card. Blocked while identity is ambiguous or the mock source is undecided.

## Tools

`sai lens find`, `rg` in the shell with explicit paths, `git rev-parse`, `git worktree add`, `Get-FileHash`, a structured question for each choice.

## Guardrails

- No mock reads, no legacy reads beyond identity (keep Stage 1 and Stage 2 blind if they run in this session).
- **Search with `rg` in the shell and explicit paths, never the Cursor Grep tool.** Given an explicit path, it still searched every workspace root, the mock folder included (Locations IN-1).
- Creating the worktree and branch is local; no push.

## Gaps logged

- **No Atlas (P0).** 0001 resolves identity against a versioned Atlas; none exists. The scope card is hand-built and the Atlas key is `null`.
- **Branch timing.** 0001 is silent on when the build branch is created. Chosen: before G0 (step 7), so the scope card and the packet live on the branch that ships them; it is local and undone if G0 says stop (Locations D-4).
- **Dependencies.** Stage 0 does not run `npm ci`; nothing before Stage 5 needs `node_modules` ([stage 5](stage-5-design-and-plan.md#inputs)). The packet commit then goes in without the husky hooks; log it.
- **Budget (OQ-12).** No per-page budget is set; record actuals in `rollover-state.yaml` `log` for the pilot metrics.
