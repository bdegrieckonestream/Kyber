# Lens usage and the skill's scripts (Stage 1)

How the scripts run Lens v0 without disturbing other agents, what its queries miss, and every script in `scripts/`. Learned in the first two Stage 1 runs (Case 3 Feature Library and Case 2 Locations, 2026-10-13) and the runtime profile (`p01-phase1-runtime-profile.md`); the gaps are rows in the P1 tooling ledger.

## The Lens CLI is not in this repo

Every `sai lens` call here uses `sai.exe` built from `DataSenseSoftware/ais-sdk-sensibleai` branch `feature/sai-lens-v0` (`eng/src/SensibleAI.Eng.Lens`, `eng/src/SensibleAI.Eng.Cli`), found through `SAI_LENS_REPO` or `C:\dev\repos\ai-solutions\ais-sdk-sensibleai`. Install, build, verify (`sai lens --help`), and what to do when it is missing (stop and tell the user, never fake the index): [SETUP.md](../SETUP.md#the-lens-cli).

## Checkouts and pins

| Repo | Use | Never |
| --- | --- | --- |
| Solution (`ais-for`) | A detached worktree at `origin/dev`. Default `ais-for-worktrees/dev-lens`; prepare records the commit, the dirty flag, and whether HEAD equals the local `origin/dev` ref (`--fetch` updates the ref first) | The user's main checkout (it is on someone's branch) |
| Frameworks | Same, `ais-frameworks-worktrees/dev-lens` | |
| XBR | `xperiflow-business-rules-worktrees/dev-lens`, detached at `origin/dev`; create it with `git worktree add --detach <path> origin/dev` if missing. `--xbr-repo none` for a solution without XBR | The main checkout: it is often dirty on another branch and pulls in extra projects |

Prepare writes each commit and dirty flag into `prepare.json`, the summary, `00-page.md`, and the drafted `requirements.yaml` `sources`. It never checks out, resets, or switches anything. **Which XBR commit FOR expects is not known.** Against XBR `origin/dev` the semantic load had 88 errors; against a dirty `dev-unification` checkout, 155; the 2026-10-09 store, 5. Fact counts stayed within one call edge each time.

## The shared store (one per commit set)

Indexing is deterministic: two indexes of the same three commits, hours apart, produced byte-identical facts (runtime profile, Section 3.3). So every page at one commit set shares one store:

```
%LOCALAPPDATA%\sai\lens\shared\<solution commit 12>-<frameworks 8>-<xbr 8 | noxbr>[-v<hash8>]\      the store (files read-only)
%LOCALAPPDATA%\sai\lens\shared\<key>.json                                                         sidecar: commits, how it was built
%LOCALAPPDATA%\sai\lens\shared\<key>.solution-facts\                                              per-solution facts (below)
```

The `-v<hash8>` suffix appears only for a non-default index (`--project`, `--config`, `--os-app-path`). Prepare uses the store when its `manifest.json` names the same three commits with `dirty: false`. Otherwise it builds it once: takes `<key>.lock` (another agent waits for it), indexes into `<key>.building-<pid>`, verifies the manifest, renames it into place, and marks the files read-only. `sai lens index --out` still rewrites `latest.txt` (Lens v0), so prepare saves its exact bytes before and writes them back after; other agents may see the temporary value for the few minutes the index runs. **A dirty input forces a private store** at `%LOCALAPPDATA%\sai\lens\private\<page-slug>-<key>-dirty\`, reused only by the same page.

Adopt an existing store that was built from the same commits (prepare checks the manifest and copies it into the scheme): `--adopt-store <path>`. Current: `shared\1a90919311c6-45798b16-b3854e00` (ais-for `1a90919311c6`, ais-frameworks `45798b16`, XBR `b3854e00`), adopted from the runtime profile's store.

Prepare builds `sai.exe` (one `dotnet build eng/src/SensibleAI.Eng.Cli`) only when it is missing or older than the newest file under `eng/src/SensibleAI.Eng.Lens` and `eng/src/SensibleAI.Eng.Cli`. **Never call `eng\sai.ps1`** from a script or a run: it rebuilds through `dotnet run` on every call (34 to 71 s, 0.2 to 0.7 MB of build output).

**Judge the load** when a store is new: compare its `manifest.json` (copied to `lens-runs/run-NN/00-manifest.json`) with the last one for the same solution commit: `roslyn.error_diagnostics`, `unresolved_symbol_errors`, `roslyn.projects`, and every entry in `counts`. Equal counts with more errors: note it and continue. A count that drops: stop and ask; facts may be missing.

## Per-solution facts (once per commit set)

`scripts/build_solution_facts.py` (prepare calls it) runs `sai lens page --json` for every page definition once and writes `<key>.solution-facts/`:

| File | What | Used in |
| --- | --- | --- |
| `page-index.md` | Every page definition: location, heading, root dashboard, parent, own dialogs, swapped-in surfaces | step 1 |
| `dialog-hosts.md` | Every dialog and swapped-in dashboard with the page families that open it, its maintenance unit, and framework-copy flag | step 5 (shared-surface signal 1 and 2) |
| `navigation.md` | FSLT tree; each level's `NavigationRestriction` messages, conditions, citations, and the navigation type that runs them; callers of `CheckNavigationRestriction*` outside the FSLT definitions (legacy path candidates); dashboard profiles when there is no FSLT. All `static` | step 7 |
| `frame-chrome.md` | Per FSLT section: Q3 owners and effect rows on at least 75% of its pages (frame chrome, shared preludes) | dossier ranges |
| `visible-text.tsv` | Component text and tooltips, page names and headings, dialog captions, display items, user messages, C#-built tooltips, C# string constants, each with owner and citation | steps 1 and 4 (`find` matches names only) |
| `solution-facts.json` | All of it, for the scripts | |

About 3 minutes once per commit set (2 1/2 of them page queries). Four FOR page definitions return no dossier (no resolvable dashboard); `pages_without_dossier` lists them.

## What the queries miss (and what to do)

| Query | Gap | Do instead |
| --- | --- | --- |
| `find` | Matches names only (page type and name, dashboard, component, parameter, adapter, handler, member, effect text), never component `Text`, `ToolTip`, `DetailPageName`, display items, or C# string constants; stops at 50 hits silently | `visible-text.tsv`; prepare `--text "<label>"` |
| `trace` | Takes a component name; a dashboard name answers "No action bindings". A parameter-valued key traces every candidate option (0.2 MB) | Prepare traces grids, BI Viewers, multi-binding controls, and boundaries only; Q3 says the same for the rest |
| `page` Q1 | No `Text` or `ToolTip` column, so XML pages show no visible labels | `06-page-own-facts.txt` |
| `page` Q7, Q9 | Solution-wide on FSLT: 80 to 90 % of Q7 and about 60 % of Q9 are chrome and other sections | The own-row ranges in the summary and `dossier-index.md` |
| `page` Q3 | Includes chrome and shared-surface actions; effects repeat per action | The own Q3 headings by line range |
| `page` / `coverage` on a parent FSLT page | Does not aggregate sub-pages: 0 bindings when the parent's `DashboardName` has no XML (Features), Q2 omits sub-page slots and helper-written slots (Locations) | Prepare queries every sub-page, and the parent and siblings of a sub-page target |
| `page --json` | Can emit a string with unescaped quotes (invalid JSON, `SettingsDialogDefinition`); empty for a page definition with no resolvable dashboard | Prepare repairs the quotes line by line and says so in its log |
| `coverage` | Not page-scoped; hides `not_indexed` boundaries | Page-owned holes in the summary; step 3 |
| Effects | No `ShowMessageBox` + `Message`, `StopUIAction`, session state (`CacheUtil`), most `BRApi` areas, BI Viewer layouts, table-editor saves, display items, captions, dialog sizes | `09-source-scan.txt`, `07-xml-literals.txt`, `08-biviewer.txt`, and the source-only pass; recipes in [platform-fallback.md](platform-fallback.md#5-not-lens-facts-even-on-an-ais-page) |

## PowerShell 5.1 hygiene

The agent shell stays Windows PowerShell 5.1, and each call costs 10 to 40 s before it runs. Do the work in one Python process (prepare) and read files with the file-read tool.

- `>` writes UTF-16 LE; the scripts write UTF-8 themselves. If you must redirect, use `| Out-File -Encoding utf8`.
- Python's console encoding here is cp1252; the scripts switch their own output to UTF-8.
- Patterns containing `"` are mangled when passed to `rg`; use single-quoted patterns without `"`, and `-F` for literals. Put several `-e` patterns in one `rg` call.
- Never edit files with multi-line `-replace`: CRLF breaks the match (3 min lost in Feature Library). Use the edit tool.
- `Get-ChildItem` and `Get-Content` fail on long `project/` paths; the scripts use the `\\?\` prefix. Use `rg --files` in the shell.

## Scripts

All read-only on the input repos. Python 3.10 or later; standard library only, except PyYAML for `render_and_check.py` and `draft_requirements.py --compare`. Prepare installs PyYAML once into `%TEMP%\pyyaml-rollover` when it is missing, and both scripts add that folder to `sys.path` themselves (no `PYTHONPATH` needed). By hand: `python -m pip install --target "$env:TEMP\pyyaml-rollover" pyyaml`.

| Script | Does |
| --- | --- |
| `prepare_page.py --page <type or dashboard> --out <package>` | Everything before reading (SKILL.md step 0). Writes `lens-runs/run-NN/` (next free number, or `--run NN`): `prepare-summary.md`, `dossier-index.md`, `README.md` (commands and timings), `prepare.json`, `00-manifest.json`, `01-find-*`, `02-coverage-*`, `03-page-*.md`, `json/03-page-*.json` (git-ignored), `04-slots-*`, `05-trace-*`, `06-page-own-facts.txt`, `07-xml-literals.txt`, `08-biviewer.txt`, `09-source-scan.txt`, `10-references.txt`; prefills `00-page.md` and `02-optimal-context.md` when absent (`--force-docs` to overwrite); then runs `draft_requirements.py` (`--no-draft` to skip). Options: `--solution-repo`, `--frameworks-repo`, `--xbr-repo <path or none>`, `--project` (repeat), `--config`, `--os-app-path`, `--code`, `--store`, `--adopt-store`, `--fetch`, `--text` (repeat), `--trace` (repeat), `--workers` |
| `build_solution_facts.py <store> --solution-repo <path>` | The per-solution facts above (`--force` to rebuild) |
| `draft_requirements.py <package>` | Drafts `requirements.yaml`, `surface-refs.yaml`, `nav-map-entry.yaml` from `prepare.json` and the dossier JSON (writes `*.draft.yaml` if a file exists; `--force` overwrites). `--compare <finished requirements.yaml>` reports which finished LRs have a stub (by evidence or dossier lines, literal, key, or frame boundary) and which stubs are spurious |
| `render_and_check.py <package> [--partial] [--check-only] [--out-dir <dir>]` | The mechanical self-check and the render of `01-legacy-requirements.md`; writes `self-check.txt`; exit 1 on a problem. `--partial` skips drafts while you write; the final mode fails on drafts, placeholders, bad citations, unknown links that do not agree both ways, and a `chrome_surfaces` list ([requirements-v0-format.md](requirements-v0-format.md#self-check)) |
| `extract_page_facts.py <store> <root dashboard> [<dashboard> ...]` | Each own component's type, text, tooltip, bound parameter, UI action, `dashboardForDialog`, redraw list, bindings, slot values; dialog host counts and every C# `dialog_launch` (prepare runs it) |
| `decode_biviewer.py <BI Viewer .xml> [...]` | Decodes the Base64 DevExpress layout in `<report>`: items, object data sources, measure and dimension bindings, `ActionNameValuePairs` (prepare runs it on own BI Viewers) |
| `rollover_lib.py` | Shared helpers (store key, `latest.txt` guard, git state, long paths) |

Scripts for the later stages (same Python and PyYAML rules):

| Script | Stage | Does |
| --- | --- | --- |
| `check_mock_requirements.py <packet>\evidence\mock [--check-only] [--out-dir <dir>]` | 2 | The `mock-requirements/v0` self-check and the render of `02-mock-requirements.md`; cross-checks `clarifications.yaml` and `interactions.yaml` both ways; exit 1 on a problem |
| `check_register.py <packet> [--stage N] [--check-only] [--out-dir <dir>]` | 4, 7 | The `consolidated-requirements/v0` self-check against both source files, `contracts/needs.yaml`, `run/decisions.md`, and `rollover-state.yaml`; the render of `0003-consolidated-requirements.md`. `--stage` limits statuses (4 and 5: up to Baselined) and, at 7, turns G7's blocks into problems |
| `cdp_png.py <out.png> [--logs <folder>]` | 2, 6, 7 | Decodes the newest `Page.captureScreenshot` response the IDE browser saved ([browser-capture.md](browser-capture.md)) |

**Host counts beyond the facts:** `10-references.txt` lists every C# reference to the page's dashboards (by name and by the constants that hold them) and every `{Option=<data set>}` reuse in the solution's XML; `rg -n '<OpenMethod>\(' '<solution>\src'` finds C# callers of an opening method. Count hosts in dead legacy shells separately.
