# os-test-ui setup

What a Windows machine needs before the skill can verify a Synapse PR. Do these once. The machine is ready when this prints `Ready for os-test-ui.`:

```powershell
& <skill folder>\scripts\check_setup.ps1   # the folder holding SKILL.md, for example <Kyber-OneStream>\skills\os-test-ui
```

The check is read-only. Each line is `OK`, `WARN` (the run can go on; the line says what is lost), or `FAIL` (fix it first, using the section of this file the line names). Handing the skill to someone to try: [HANDOFF-TEST.md](HANDOFF-TEST.md).

## What you need, at a glance

| Requirement | Why the skill needs it | Section |
| --- | --- | --- |
| The skill, through Kyber's OneStream layer (or `ben-datasense-workflows`) | The layer's `ui-proof` slot points at `skills/os-test-ui/`; Kyber hands its path to the run | [The skill](#the-skill) |
| Git, Node 24.x, npm 11.x, Python 3.10+ | Worktrees, Synapse dev servers, the Playwright runner, the auditor (stdlib only, no pip installs) | [Tools](#tools) |
| GitHub CLI 2.99.0+, logged in as you | Reads the PR (`gh pr view`, `gh pr diff`); posts the optional comment | [GitHub CLI](#github-cli) |
| A Synapse clone with `.env` and a working `.npmrc` | The PR and base worktrees are made from it; `npm ci` reads its feed credential | [Synapse](#synapse) |
| A local Xperiflow engine on `http://localhost:11177` | The pages under test read real engine data; every claim runs on it, never on a mock | [Xperiflow](#xperiflow) | <!-- pragma: allowlist secret -->
| The Playwright MCP in Cursor | The agent looks at the page once to find locators, and for optional exploration | [Cursor](#cursor) |
| Atlassian MCP (optional) | Quotes the Jira ticket's expected results; without it those claims are marked inferred | [Cursor](#cursor) |

The Playwright runner itself (`@playwright/test` and a headless Chromium) is **not** something you install: the skill's step 2 runs Kyber's preflight (`skills/kyber/scripts/ensure_playwright.ps1`, or `.sh` on Linux, found by `scripts/find_preflight.ps1` in the Kyber run's kyber skill, a kyber skill beside this one, or the Kyber clone in `~/.kyber/kyber`), which installs the harness's pinned version outside every repo, into `%LOCALAPPDATA%\os-test-ui\harness` (about 2 minutes, 118 MB), and checks that Chromium starts. It uses the public npm registry, not the `@onestack` feed, and Playwright's browser download host. Without network access to both, or on a Linux VM without sudo for Chromium's system libraries, the preflight stops with the reason and the run stops with it.

## The skill

Install Kyber and the OneStream layer (`bdegrieckonestream/Kyber-OneStream`, see its README), and list the layer in `layers` in `~/.kyber/config.json`. The layer fills Kyber's `ui-proof` slot with this skill (`skills/os-test-ui/` in the layer repo), so a `/kyber` run on a Synapse UI PR reaches it through the slot; the run block names its path.

The skill's author keeps a second copy in `ben-datasense-workflows` (`.cursor/skills/os-test-ui/`), where Cursor loads it without Kyber. It is the source of this one. Do not copy from the stale one on `ais-sdk-sensibleai`'s `feature/sai-lens-v0` branch: its `scripts/mock_xperiflow.py` is unfixed (see the SSRF note in [SKILL.md](SKILL.md#status-draft)).

## Tools

| Tool | Version | Install | Check |
| --- | --- | --- | --- |
| Git | any recent | [git-scm.com](https://git-scm.com/download/win) | `git --version` |
| Node | **24.x** (Synapse's `engines`) | nvm-windows: `nvm install 24`, `nvm use 24` (Synapse `docs/contributing/developer-onboarding.md` section 3); Linux: nvm `nvm install 24` (`stack.sh` uses the newest `~/.nvm` v24) | `node --version` |
| npm | 11.x (comes with Node 24) | | `npm --version` |
| Python | **3.10 or later** | [python.org](https://www.python.org/downloads/windows/) or a conda env; tick "Add to PATH" | `python --version` must not open the Microsoft Store |
| PowerShell | Windows PowerShell 5.1 (built in) or PowerShell 7 | | |

The scripts use only the Python standard library; there is nothing to `pip install`. If `python` resolves to `...\WindowsApps\python.exe`, that is the Store alias: turn it off in Settings > Apps > Advanced app settings > App execution aliases, or put a real Python first on `PATH`.

## GitHub CLI

1. Install GitHub CLI **2.99.0 or later** (`winget install --id GitHub.cli`, or [cli.github.com](https://cli.github.com/)). 2.99.0 added `gh pr comment --attach`, which step 13 uses for screenshots and clips; tested on 2.102.0.
2. `gh auth login` as **yourself** (GitHub.com, HTTPS, browser login). A GitHub App token cannot upload attachments.
3. If `DataSenseSoftware` enforces SSO, authorize the token for the org when the browser asks.

Check: `gh repo view DataSenseSoftware/synapse --json name` prints the name.

**Linux cloud VM (no sudo, no system install).** The distro `gh` is too old for `--attach` (Ubuntu ships 2.45). Download the release binary into a temp directory and call it by full path:

```bash
mkdir -p /tmp/ghdl && cd /tmp/ghdl
V=$(curl -sL https://api.github.com/repos/cli/cli/releases/latest | python3 -c "import json,sys;print(json.load(sys.stdin)['tag_name'])")
curl -sL -o gh.tgz "https://github.com/cli/cli/releases/download/$V/gh_${V#v}_linux_amd64.tar.gz" && tar xzf gh.tgz
export GH=/tmp/ghdl/gh_${V#v}_linux_amd64/bin/gh; $GH --version        # must be 2.99.0 or later
$GH auth status                                                          # must show the user's account (GH_TOKEN), not a bot
$GH pr comment --help | grep -i attach                                   # --attach is listed
```

The VM's `GH_TOKEN` is the user's personal access token, which is what `--attach` needs. A second `cursor` login in `gh auth status` is the GitHub App and cannot upload; leave `GH_TOKEN` set so `gh` uses the user. `check_setup.ps1`'s `gh upload` line WARNs when `gh api user` is not a user (the App, a bot, or a `cursor` login) or when a cloud VM has no `GH_TOKEN`, and says that step 13 then publishes the screenshots and clips from `<os-test-ui home>/harness/runs/<run>/evidence` to the repo's `kyber-media` branch with Kyber's `kyber_pr_media.py publish`: images show inline and each clip shows as a GIF with its MP4 linked under it. That needs only the git push a cloud agent already has. For clips that play as videos, add the user's PAT as the team or personal secret `GH_TOKEN` and start a new agent. Never give the Cursor GitHub MCP or `ManagePullRequest` a media file (see the Guardrails in [SKILL.md](SKILL.md)).

The skill only reads from GitHub. It posts one PR comment only when you ask for it in the session; it never reviews, approves, or pushes.

## Synapse

The skill never edits or switches the branch of this checkout. It creates detached worktrees beside it (`<parent>\synapse-worktrees\<your user name>\pr-<N>` and `pr-<N>-base`) and reads this checkout's `.env` and `.npmrc` in place.

1. **Clone** `DataSenseSoftware/synapse` to `C:\dev\repos\ai-xperiflow\synapse`. A Cursor cloud agent's clone at `/agent/repos/synapse` (Linux) or `C:\agent\repos\synapse` (Windows) is found too. Somewhere else? Set `OS_TEST_UI_SYNAPSE` to its path (user environment variable, then restart Cursor), and the skill and `stack.ps1` use it (`scripts/synapse_path.ps1` picks the path).
2. **`.env`:** `Copy-Item .env.example .env`. Nothing in it needs editing for this skill: each run writes a `.env.local` in the worktree with dev auth (`USE_DEV_AUTH=true`) and the engine URL, which override `.env`. <!-- pragma: allowlist secret -->
3. **`.npmrc` for `@onestack/*`:** `az login`, then `npm run npmauth` in the checkout (Synapse `docs/contributing/developer-onboarding.md` section 5; the PAT fallback is in `.npmrc.example`). On a cloud agent, where there's no `az login`, run `scripts/write_npmrc.ps1 -Path <checkout>/.npmrc` (`write_npmrc.sh <checkout>/.npmrc` on Linux without pwsh). It writes the feed credential from `AZURE_DEV_OPS_PAT`, else `XPF_PACKAGE_PAT`, and says which one it used. A run launched from the Cursor Teams integration gets only team and environment secrets, so a personal `AZURE_DEV_OPS_PAT` is missing there; keep one of the two as a team secret.
4. **Prove the feed once:** `npm ci` in the checkout. It must finish without `E401` or a 404 on `@onestack/...`.

The `npmauth` token lasts about **one hour**, and every run does two `npm ci` installs with it. Run `npm run npmauth` in the checkout right before you start a run. A run that hits `E401` stops and asks you to do that; it never works around it.

Disk: each run adds two worktrees, each with its own full `node_modules` and `.next`. The skill leaves them for reruns and lists them at the end; remove them when you are done (`git -C <synapse> worktree remove <path>`).

## Xperiflow

The skill tests pages against a local engine on `http://localhost:11177`, either Docker Xperiflow (`docker ps` lists `xperiflow-fastapi`) or IIS. Any working local Xperiflow setup is fine; if you have Lumen set up, you already have one. Local engines need no token. <!-- pragma: allowlist secret -->

- **No engine yet.** `check_setup.ps1` says which case this machine is when the engine doesn't answer: Docker runs here (start xperiflow's `docker/mounted-app` stack), SQL Server is here (start the engine against it), a Linux machine with sudo (Kyber's `xpf-cloud-pull` `cloud_pull.ps1 -Platform linux` installs Docker, SQL Server 2025, Azurite and the engine, pulls a project and starts the engine; it needs, as team or environment secrets, a Python feed token (`UV_PUBLISH_TOKEN`, `AZURE_DEV_OPS_PAT` or the team `XPF_PACKAGE_PAT`) and the service principal (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_CLIENT_SECRET`); `SITE_NAME` is optional), or a `machine` FAIL when none of those holds, such as a Windows VM with no Docker and no SQL Server. That machine can't run the skill; use a Linux cloud agent, or install Docker Desktop or SQL Server 2025 and the IIS engine (the Forecast React Windows VM's `scripts/environments/forecast-react/setup-windows.ps1 install` installs SQL Server 2025).
- **Projects matter.** The skill finds an existing project in the state each claim needs (with a forecast, with a challenger, and so on). An engine with no projects needs seeding first (a simulator submission; SKILL.md step 4): mock-backed claims are never accepted. A Forecast project with at least one completed build (for example a PennyBlack sim) is enough for most Forecast pages.
- **Read-only.** The skill only sends GETs and documented read-only query POSTs to the engine. Anything that would write (create, save, run a job) is asked for first; test data is seeded on a disposable local engine before the run, never mocked.
- **No mock in a counted run.** `mock_xperiflow.py` is a debugging aid; a claim that depends on it does not freeze.

Check: `(Invoke-RestMethod http://localhost:11177/tsf/v1/projects).data.datatable.data | Select-Object ID, Name` lists projects. <!-- pragma: allowlist secret -->

## Cursor

- **Playwright MCP (required).** Settings > Tools & MCP: install the Playwright plugin, or add a server named `playwright` with command `npx` and args `@playwright/mcp@latest`. It opens the Chrome channel by default; on a machine without Chrome, add `--browser msedge` (Windows, where Edge is built in) or `--browser chromium` (Linux) to the args. The skill uses it in step 7 (one look at the page to pick locators) and step 9 (optional exploration). It shows up as `user-playwright` or `plugin-playwright-playwright`; either works.
- **Atlassian MCP (optional).** When the PR names an `XF-` ticket, the skill quotes the ticket's expected results from Jira. Without the MCP, it still runs and those claims cap at "Needs human".
- **Model and mode.** Agent mode. The run is long (45 to 90 minutes, mostly installs, route compiles, and replays); keep the Cursor window open.

## Ports and processes

The skill starts two Synapse dev servers (default ports 3310 and 3311) (and no mock in a counted run). It refuses a busy port and picks another, and it only ever stops processes it started itself. Your own dev server on 3000 or 3200 can stay up.

## When the check still fails

Put the `check_setup.ps1` output in a new row of [feedback.md](feedback.md) with `From: <your name>, setup`, and tell Ben. A setup step that this file got wrong is exactly what that file is for.
