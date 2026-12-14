# os-react-rollover setup

What a Windows machine needs before the skill can roll a legacy OneStream dashboard page over to React in Synapse. Do these once. The machine is ready when this prints `Ready for os-react-rollover.`:

```powershell
& <ben-datasense-workflows>\.claude\skills\os-react-rollover\scripts\check_setup.ps1
```

The check is read-only. Each line is `OK`, `WARN` (some stages lose something; the line says which), or `FAIL` (fix it first, using the section of this file the line names).

**Lumen is assumed.** This file does not set up local OneStream. It expects the Lumen local environment to be working already: the 9.5 app server on `http://localhost:9000/OneStreamApp` and Xperiflow on `http://localhost:11177` ([Lumen runbook](file:///C:/OneStreamShare/lumen-local-setup/0009-runbook-lumen-local-dev-environment.md)). The check only probes them.

## What you need, at a glance

| Requirement | Used by | Section |
| --- | --- | --- |
| This repo (`ben-datasense-workflows`), open in Cursor | The skill itself | [This repo](#this-repo) |
| A clone of `ais-sdk-sensibleai` on `feature/sai-lens-v0`, plus `OS_App_Path` | The Lens CLI: `sai lens index` and the queries. Not in this repo | [The Lens CLI](#the-lens-cli) |
| .NET 10 SDK, Python 3.10+, ripgrep, Git | Building `sai.exe`; the stage scripts; blind searches | [Tools](#tools) |
| `ais-for`, `ais-frameworks`, `xperiflow-business-rules` clones, each with a `dev-lens` worktree | The legacy source the Lens indexes (Stage 1) | [Input repos](#input-repos) |
| Synapse clone with `.env` and `.npmrc`, and an `xperiflow` clone beside it | Stage 0 creates the rollover worktree from it; Stages 6 and 7 build and run there | [Synapse](#synapse) |
| The mock folder (onestack export of the target design) | Stage 2 mock requirements | [The mock folder](#the-mock-folder) |
| Synapse branch `ben-drew/react-rollover-brainstorm` fetched | The design documents the stages cite | [Design docs](#design-docs) |
| Lumen: OneStream on `:9000`, Xperiflow on `:11177` | Stage 1 live replays, Stage 3 backend readiness, Stage 7 parity | [Lumen](#lumen) |
| Playwright MCP; GitHub CLI | Live replays and screenshots; Stage 8 PR | [Cursor](#cursor), [Tools](#tools) |

## This repo

Clone `ben-datasense-workflows` and open it in Cursor (alone or in a multi-root workspace); Cursor loads the skill from `.cursor/skills/` (Claude Code from `.claude/skills/`). The skill is invoked by name only (`disable-model-invocation`): say "run os-react-rollover" or "start a rollover of <page>".

This repo holds the skill and its Python scripts. It does **not** hold the Lens (C# code), and must not: do not copy Lens code here.

## The Lens CLI

Stage 1 runs `sai lens index` and the `sai lens` queries. That CLI is built from C# that lives only in `DataSenseSoftware/ais-sdk-sensibleai`, on branch **`feature/sai-lens-v0`** (not merged to `dev`):

| Project | Path in that repo | Role |
| --- | --- | --- |
| Lens library | `eng/src/SensibleAI.Eng.Lens` (`SensibleAI.Eng.Lens.csproj`; its `README.md` is the Lens manual) | Extractors, fact store, queries |
| CLI | `eng/src/SensibleAI.Eng.Cli` (`SensibleAI.Eng.Cli.csproj`, assembly `sai`, `net10.0`) | The `sai` executable; `Commands/LensCommand.cs` registers `sai lens index, page, trace, slots, find, coverage` |

The CLI also references `src/libraries/SensibleAI.Dataflow` in the same repo, so build from a full clone, not a copy of two folders.

**Install** (once per machine):

```powershell
git clone https://github.com/DataSenseSoftware/ais-sdk-sensibleai C:\dev\repos\ai-solutions\ais-sdk-sensibleai
git -C C:\dev\repos\ai-solutions\ais-sdk-sensibleai checkout feature/sai-lens-v0
$env:OS_App_Path = 'C:\Program Files\OneStream Software Archive\920\OneStreamAppRoot\OneStreamApp'   # your OneStream app folder: it must hold OneStream*.dll
```

`OS_App_Path` must be set for the build, because the CLI project references `$(OS_App_Path)\OneStream*.dll`. Set it in your user environment so every shell has it. Another clone location: set `SAI_LENS_REPO` to it (the scripts and `check_setup.ps1` read it; the default is `C:\dev\repos\ai-solutions\ais-sdk-sensibleai`).

**Build:**

```powershell
cd $env:SAI_LENS_REPO   # or the default path above
dotnet build eng/src/SensibleAI.Eng.Cli
```

The executable is `eng\src\SensibleAI.Eng.Cli\bin\Debug\net10.0\sai.exe`. You normally skip this step: `prepare_page.py` builds it once, and again only when the Lens sources change. Never use `eng\sai.ps1` for this; it rebuilds on every call.

**Verify:**

```powershell
& "$env:SAI_LENS_REPO\eng\src\SensibleAI.Eng.Cli\bin\Debug\net10.0\sai.exe" lens --help
```

It must list `index`, `page`, `trace`, `slots`, `find`, and `coverage`. `scripts/check_setup.ps1` runs the same check (`OK sai lens`). Check the branch too: `git -C <ais-sdk-sensibleai> branch --show-current` prints `feature/sai-lens-v0`.

**If it is missing** (no clone, wrong branch, no `OS_App_Path`, build fails, or `sai lens --help` does not list the subcommands): **stop and tell the user** what is missing and the commands above. Do not fake the index: no hand-written store, no dossier written from source alone in place of Lens output, no `--xml-only` run passed off as the full index. (A `websmith-dash` page needs no Lens; that path is in SKILL.md.) The skill's scripts raise an error that says the same.

The Lens keeps its stores under `%LOCALAPPDATA%\sai\lens\`. The first page on a new set of commits takes about 8 extra minutes (index and facts); later pages reuse the store.

## Tools

| Tool | Version | Install | Check |
| --- | --- | --- | --- |
| .NET SDK | **10.x** (the Lens targets `net10.0`) | [dotnet.microsoft.com](https://dotnet.microsoft.com/download/dotnet/10.0) or `winget install Microsoft.DotNet.SDK.10` | `dotnet --list-sdks` lists a `10.` line |
| Python | **3.10 or later** | python.org or a conda env | `python --version`, not the Microsoft Store alias |
| PyYAML | any | Installed for you by `prepare_page.py` into `%TEMP%\pyyaml-rollover` on first run. By hand: `python -m pip install --target "$env:TEMP\pyyaml-rollover" pyyaml` | |
| ripgrep | any | `winget install BurntSushi.ripgrep.MSVC` | `rg --version` in a new terminal |
| Git | any recent | | |
| GitHub CLI | any recent, logged in (`gh auth login`) | `winget install --id GitHub.cli` | Only Stage 8 (PR) needs it, and only after your approval |

ripgrep must be on `PATH` as `rg`: the blind stages search with `rg` in the shell on explicit paths, because Cursor's own search can reach into the mock folder and break the blind rule.

Node 24 and npm come with the Synapse setup below.

## Input repos

The Lens reads the legacy solution from clean worktrees at `origin/dev`, never from your main checkouts (they are usually on another branch). Defaults are siblings of the Lens clone (`ais-sdk-sensibleai`):

```powershell
cd C:\dev\repos\ai-solutions
foreach ($r in 'ais-for', 'ais-frameworks', 'xperiflow-business-rules') {
  if (-not (Test-Path $r)) { git clone "https://github.com/DataSenseSoftware/$r.git" }
  git -C $r fetch origin dev
  if (-not (Test-Path "$r-worktrees\dev-lens")) { git -C $r worktree add --detach "..\$r-worktrees\dev-lens" origin/dev }
}
```

To move a worktree to the latest `dev` later: `git -C <repo>-worktrees\dev-lens checkout --detach origin/dev` after a fetch, or pass `--fetch` to `prepare_page.py`. A dirty worktree still works, but prepare builds a private store for it.

Another solution than SensibleAI Forecast (`ais-for`)? Pass `--solution-repo`, `--project`, `--config`, `--code`, and `--xbr-repo` to `prepare_page.py` ([lens-and-scripts.md](references/lens-and-scripts.md)).

## Synapse

1. Clone `DataSenseSoftware/synapse` to `C:\dev\repos\ai-xperiflow\synapse` and `DataSenseSoftware/xperiflow` to `C:\dev\repos\ai-xperiflow\xperiflow`. They must be siblings: Synapse's `npm run sync:spec` reads `../xperiflow/...`, and Stage 0 creates the rollover worktree as another sibling (`C:\dev\repos\ai-xperiflow\synapse-rollover-<page-slug>`).
2. Node 24.x via nvm-windows, `.env` from `.env.example`, and `.npmrc` via `az login` then `npm run npmauth` (Synapse `docs/contributing/developer-onboarding.md` sections 3 to 6). Run `npm ci` once to prove the feed works.

The skill never switches branches in this checkout. It copies `.env` and `.npmrc` into the rollover worktree (both are git-ignored, never committed) and writes `.env.local` there for dev auth. The `npmauth` token lasts about an hour; re-run it before Stage 6 installs.

## The mock folder

Stage 2 writes the mock requirements from the target design: the onestack-themed HTML export of SensibleAI Forecast (`SensibleAI Forecast v3 OneStack.dc.html`, its `onestack/` folder, standalone screen files, and `uploads/shipped-ui-screenshots/`). It is not in any repo. Get the folder **SensibleAI Forecast Onestack Theme vCFH** from Ben (or the design owner) and either:

- unzip it to `%USERPROFILE%\Downloads\SensibleAI Forecast Onestack Theme vCFH` (the default), or
- put it anywhere and set the user environment variable `ROLLOVER_MOCK_DIR` to that folder, then restart Cursor.

A page with no mock: tell the agent at Stage 0 ("no mock"); Stage 2 then has nothing to read.

## Design docs

The stages cite the rollover design documents in Synapse under `docs/worklog/2026-10-08-dashboard-rollover-agent/`, which are on branch **`ben-drew/react-rollover-brainstorm`**, not `dev`. Fetch it so the agent can read them without switching your checkout:

```powershell
git -C C:\dev\repos\ai-xperiflow\synapse fetch origin ben-drew/react-rollover-brainstorm
```

The agent reads them with `git show origin/ben-drew/react-rollover-brainstorm:<path>` or from a worktree of that branch.

## Lumen

Assumed working (see the top of this file). What each stage uses:

- **OneStream on `localhost:9000`:** Stage 1's live replay of the legacy page, and Stage 7's parity screenshots. Read-only, and only after you consent in the session; writes (save, delete, run a job) need your consent per named test project.
- **Xperiflow on `localhost:11177`:** Stage 3 backend readiness and Stages 6 and 7 live verification, against real data on a local project.
- **The job caller:** only for a write replay that queues a job. The skill checks it with `xpd caller status` (Ben's Docker CLI in `ben-datasense-workflows`). Without `xpd`, start the caller the way your Lumen setup does, or tell the agent to skip job-queuing replays; it records them as not verified live.

The Docker stack and OneStream are shared by every session on the machine. The skill never restarts them without asking.

## Cursor

- **Playwright MCP (required for live work).** Settings > Tools & MCP: install the Playwright plugin, or add a server with command `npx` and args `@playwright/mcp@latest`. Used for live replays on OneStream and screenshots of the React page.
- **onestream_db MCP (optional).** Read-only SQL checks against the local Framework and project databases (which projects have the data a state needs).
- **Atlassian MCP (optional).** Reads the rollover's Jira ticket at Stage 0.
- **Agent mode.** Every stage ends at a gate that waits for you. Plan one stage per session or two; a full rollover is days, not hours.

## Feedback

Every run writes a `skill-feedback.md` in its packet. Copy the rows that are about the skill itself (not the page) into this skill's [feedback.md](feedback.md), so they are not lost in a packet nobody reads. A setup step that this file got wrong goes there too, with `From: <your name>, setup`.
