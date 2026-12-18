# Changelog

One section per plugin release, one line per item bump. Plugin versions follow SemVer: major for a router or `config/schema.json` `schemaVersion` change, minor for a new or changed playbook or a new skill, patch for small skill fixes.

## 0.22.1

Folds in what a Linux cloud-agent bug-repro run (xpf-cloud-pull, then os-test-ui against Synapse) had to fix by hand, so the next run does it itself. That run's injected `AZURE_CLIENT_SECRET` was refused (AADSTS7000215) before any DB moved. The engine on the `appnet` bridge timed out logging in to SQL Server (HYT00) until `net.bridge.bridge-nf-call-iptables=0`, and FastAPI retried its embedding calls forever because the host's iptables-legacy FORWARD dropped `br-*` traffic. Synapse's first page 500'd on a missing `AUTH_SECRET`. Screenshots were taken while a table still said "Loading metrics…", and API numbers were compared under other settings than the page's. Posting the screenshots failed late, because the VM's `gh` was the Cursor GitHub App. Proved live on a cloud VM: `linux_bootstrap.py secrets` with the injected service principal got a token, and with a wrong secret failed at once with the AADSTS7000215 stale-team-secret line. `check_setup.ps1`'s `gh upload` line was OK with the user's `GH_TOKEN` and WARNed without it.

- skill `xpf-cloud-pull` v12 → v13: `linux_bootstrap.py`'s secrets step requests one client-credentials token when the three `AZURE_*` secrets are set, and on AADSTS7000215 or 7000222 stops with a FAIL that says the cloud-agent (team) `AZURE_CLIENT_SECRET` is stale and to update it, never retried. Another 400/401 names all three secrets, and no answer is a WARN. `Connect-CloudPullAzure` gives the same message when `az login` refuses the secret. `prepare` sets `net.bridge.bridge-nf-call-iptables=0` when it is 1. `engine` probes `openaipublic.blob.core.windows.net:443` from inside fastapi before waiting on it. When the probe fails, it adds the `DOCKER-CT`/`DOCKER-FORWARD` `br-+` rules (`-C` first, so reruns add nothing; `FORWARD` without those chains) and restarts fastapi, with a WARN if it still can't get out. The engine counts as up only when the proxy answers and `/tsf/v1/projects` lists the pulled projects, not when the container reports healthy, and a timeout names fastapi's health. SKILL.md's Linux section says so. Description still accurate.
- skill `os-test-ui` v8 → v9: `stack.sh up` writes a local 64-hex `AUTH_SECRET` to `.env.local`, keeps it across ups and exports it to `next dev`. It already unset the injected `AZURE_STORAGE_*` and put Node 24 first. `check_setup.ps1` adds a `gh upload` line that WARNs when `gh api user` is not a user (the Cursor App, a bot, a `cursor` login) or a cloud VM has no `GH_TOKEN`, and says where the screenshots will be saved. The procedure says to raise that at intake, to take hierarchy names from `GET /analytics/options?buildinfo_id=N` instead of assuming `Base`, and to call the API with the page's settings (missing-actuals mode). It also notes that chart date chips are the first and last bucket, not the scored window, and that a table is ready when its loading text is gone and the target cell is visible. synapse-stack.md has the `AUTH_SECRET` note and troubleshooting row, and SETUP.md describes the `gh upload` line. Description still accurate.
- Tests: the bootstrap stops on a stale or expired secret before any command and posts once, names all three secrets on another refusal, never prints the secret or token, WARNs when login is unreachable and skips the check without the secrets. It also covers the sysctl set only when 1, the egress rules added once and before the restart (or into `FORWARD`), a still-blocked egress WARN, and an engine that is up only once the proxy lists the projects. `cloud_pull_secrets.ps1 write` with a refused `az login` names the stale team secret after one attempt. New `tests/test_stack_sh.py` runs `stack.sh up` and its launcher with stubs and checks `AUTH_SECRET`, the unset storage variables and Node 24. New `tests/test_check_setup.py` checks the `gh upload` line.

## 0.22.0

Runs launched from Teams in the Forecast React environment now get the current Kyber and can set up the Linux pull with only team secrets. On 2026-12-17 two such runs (synapse PRs 379 and 380) both recorded Kyber 0.20.3. The second started at 02:08 UTC, six minutes after 0.21.0 merged, because the environment clones Kyber when its snapshot is built (that snapshot at 01:37 UTC) and every run reuses that checkout. Neither run had `linux_bootstrap.py`. With it, such a run would still have stopped: 0.21.0 asked for `SITE_NAME` and `UV_PUBLISH_TOKEN`, neither of which is a team secret, while the team `XPF_PACKAGE_PAT` reads the same Azure DevOps feeds. And the second run's pull failed at `import onestream`, a case the 0.21.0 `.venv` check would also have passed.

Proved on an Ubuntu cloud VM with only the service principal and `XPF_PACKAGE_PAT` set: `prepare` installed the tools, started Docker, wrote `container.env` with `SITE_NAME` from the template and built the `.venv`; `cloud_pull.ps1 -SourceEnv aistage-ais1 -ProjectIds 13` imported the bacpacs, finished the pull, pointed the engine at the stack's SQL Server and copied 5 containers.

- skill `kyber` v13 → v14: `kyber_config.py where` on a cloud VM first fast-forwards a Kyber checkout that is clean and on the remote's default branch (never another branch, local changes or local commits; `KYBER_NO_UPDATE=1` turns it off) and reports `refresh` (`updated`, `from`/`to` commits and versions, or why it was `skipped`). SKILL.md says to re-read itself when it updated; setup.md's Cloud Agent VMs says why, and what a Teams run (service account: no personal secrets, no `~/.kyber`, no `<login>/kyber-config`) needs for a config: a workspace `.kyber/config.json` or a team `KYBER_CONFIG_REPO`, else the defaults, said once and not asked.
- skill `xpf-cloud-pull` v11 → v12: `linux_bootstrap.py` takes the Python feed token from `UV_PUBLISH_TOKEN`, else `AZURE_DEV_OPS_PAT`, else the team's `XPF_PACKAGE_PAT`, for the `.venv` and the image build. Its FAIL names all three. It no longer needs a `SITE_NAME` secret: without one, `container.env`'s `SITE_NAME` is `container.env.example`'s `ais-local-{{USERNAME}}.onestreamtest.com-AIS1` with this machine's user plus `-cloud`, and the line says where it came from. The name only keys the local Azurite containers. The `.venv` counts as ready only when it also imports `environment.cloud_sync.storage_copy`, which needs the `onestream.*` feed packages. The WARN for empty `container.env` placeholders says what they serve. `check_cloud_pull.ps1`'s `team secrets` line prints the bootstrap's own line. SKILL.md says a Linux machine without `pwsh` gets it from `linux_bootstrap.py prepare`. Fixes `prepare` hanging after it starts `dockerd` on a machine without systemd: the backgrounded start kept the captured output open, so the bootstrap waited on it forever; the daemon now starts detached from it. Description still accurate.
- skill `os-test-ui` v7 → v8: `check_setup.ps1` and SETUP.md name the feed token (any of the three) and the service principal as what the Linux pull needs, with `SITE_NAME` optional. Description still accurate.
- Tests: the bootstrap on a Teams-like environment (only `XPF_PACKAGE_PAT`) prepares and builds, passing that token to uv and the image build, with `SITE_NAME` from the template. The token order, the `.venv` probe importing `storage_copy`, and the FAIL naming every token without `SITE_NAME`, in the bootstrap and in `cloud_pull.ps1`/`check_cloud_pull.ps1`. `refresh_checkout` fast-forwards a snapshot clone to a newer version, and `where` does it first on the cloud. It leaves alone local changes, another branch, local commits, `KYBER_NO_UPDATE`, and a folder that is not a git checkout. A daemon started the bootstrap's way returns at once under real `bash`.

## 0.21.0

A Linux cloud agent now sets itself up for the cloud pull and ends with a running engine, and os-test-ui's setup check says when a machine can't host an engine at all. On 2026-12-17 a run launched from Teams on the Ubuntu Forecast React VM stopped before the ai-stage pull on no Linux `sqlpackage`, no xperiflow `.env`, no Docker SQL Server or Xperiflow image, and `SITE_NAME` missing from its secrets (Teams runs get only team and environment secrets). Separately, os-test-ui on a Windows VM with no Docker and no SQL Server failed only on "the engine doesn't answer", leaving the agent to work out that the machine could never host one. Proved on 2026-12-17 on a Linux cloud agent (egress 3.41.214.78, inside the allowlisted 3.41.214.64/26) with the service principal only: with the xperiflow stack and its volumes, the `xperiflow` image and the `.venv` removed, one `cloud_pull.ps1 -Xperiflow <xperiflow> -SourceEnv aistage-ais1 -ProjectIds 13` (no `-Python`, no `.env.cloud`) wrote `container.env` and `.env`, built the `.venv` (62 s), started SQL Server 2025 and Azurite, wrote `.env.cloud.aistage-ais1`, imported the three DBs (53 s; bacpacs reused from the earlier proof), pulled, repointed project 13, copied 5 containers, built the image (122 s, with Docker's build cache) and started the engine, whose `/tsf/v1/projects` listed project 13 (`PD_SAGE_FOR_proj_20261214_pb2t`), then removed `.env.cloud.aistage-ais1`: 6 min 44 s in all. The tools and Docker were already on that VM, so the install steps ran only in the tests.

- skill `xpf-cloud-pull` v10 → v11: new `scripts/linux_bootstrap.py` (standard library only) does by itself what the first Linux proof did by hand, each step only when missing. `prepare` checks the secrets first and prints one FAIL naming each missing team secret (`SITE_NAME`; `UV_PUBLISH_TOKEN` while the `.venv` or image is missing) and where to add it. It installs the tools (ODBC Driver 18, sqlcmd, az, pwsh, `sqlpackage` in `~/sqlpackage`, azcopy, uv) and Docker, and writes xperiflow's `container.env` (from `container.env.example`, `SITE_NAME`-cloud, a kept `sa` password, Azurite storage) and a host `.env` (`localhost,14330`), only when missing or Kyber's own and never printed. It builds the checkout's `.venv` with uv, stops a running engine, and starts SQL Server 2025 and Azurite (new `scripts/compose.azurite.yml` on top of `docker/mounted-app`). `engine` builds the `xperiflow` image when missing, starts fastapi, dash and the proxy, and fails unless `/tsf/v1/projects` lists the pulled projects. `cloud_pull.ps1` on Linux runs `prepare` before the pull (`-NoBootstrap` skips it), defaults `-Python` to the `.venv`, writes `.env.cloud.<env>` with `cloud_pull_secrets.ps1` when it is missing and removes it on every exit, and runs `engine` after the copy. `check_cloud_pull.ps1` on Linux adds a `team secrets` line and makes the gaps the bootstrap fills (`sqlpackage`, `az`, `.env`, local SQL) WARNs that name it. No xperiflow change. Description still accurate.
- skill `os-test-ui` v6 → v7: when the engine doesn't answer, `check_setup.ps1` says what this machine can do: start the Docker stack, start the engine against the SQL Server here, set a Linux machine with sudo up through `xpf-cloud-pull` (naming the team secrets it needs), or a `machine` FAIL when there is no Docker daemon, no SQL Server (service, process, or listener on 1433 or 14330) and no sudo, with the alternatives. SETUP.md's Xperiflow section lists the cases. SKILL.md lets a cloud agent write SETUP.md's `.env` and `.npmrc` in its own Synapse clone (the Windows run stopped on a missing Synapse `.env`, reading the checkout rule as forbidding it). Description still accurate.
- Tests: `tests/test_linux_bootstrap.py` drives the bootstrap through a fake shell (the secrets FAIL on a clean machine with nothing installed or written, the feed token needed only while the `.venv` or image is missing, a foreign `container.env` kept, the written files and nothing printed, the `sa` password kept on rewrite, no installs on a ready machine and the engine stopped before SQL starts, the apt and download installs, no sudo, the uv build, the image build and project check, and a dry run that changes nothing). `cloud_pull.ps1` on Linux without `SITE_NAME` fails before the pull naming the team secret; the preflight's `team secrets` line and bootstrap WARN; the existing Linux pull tests pass `-NoBootstrap`.

## 0.20.3

The `@onestack` npm feed credential no longer depends on a personal secret. A run launched from the Cursor Teams integration is a service-account run, so it gets only team and environment secrets: on 2026-12-17 such a run in the Forecast React environment had no `AZURE_DEV_OPS_PAT` (Ben's is personal), while the team `XPF_PACKAGE_PAT` was set and reads the feed.

- skill `os-test-ui` v5 → v6: new `scripts/write_npmrc.ps1` (Windows PowerShell 5.1 or pwsh 7) and `scripts/write_npmrc.sh` (bash, for a Linux VM without pwsh) write a Synapse `.npmrc` for the `@onestack` feed from `AZURE_DEV_OPS_PAT`, else `XPF_PACKAGE_PAT`, name the variable they used (never its value), leave an existing file alone unless forced, and print one FAIL line saying which secret to add when neither is set. `check_setup.ps1`'s missing-`.npmrc` FAIL now names the PAT that is set and the command to write it, or says neither is and to add one as a team or environment secret. SETUP.md and step 3 say how a cloud agent writes it. Description still accurate.
- skill `synapse-live-env` v3 → v4: SKILL.md's install step names both PATs and os-test-ui's writer, and says Teams-launched runs get no personal secrets. Description still accurate.
- `scripts/environments/forecast-react/setup-windows.ps1`: the install's temporary `.npmrc` and the start's `.npmrc` come from os-test-ui's `write_npmrc.ps1`, so both phases use the same fallback; `start` WARNs with its line when neither PAT is set. The `pyxperiflow` step needs only `PrivatePipIndex`, which carries its own PAT (it used to require `AZURE_DEV_OPS_PAT` too). `check` adds an `npm feed credential` line.
- Tests: `tests/test_write_npmrc.py` runs both writers: `AZURE_DEV_OPS_PAT` first, the `XPF_PACKAGE_PAT` fallback, the FAIL line with neither (no file written), an existing file kept, and the value never printed.

## 0.20.2

Windows cloud agents, without breaking Linux. The Forecast React environment moved to a Windows VM, and running the cloud-pull preflight, synapse-live-env and os-test-ui there on 2026-12-17 turned up path and tool assumptions that are wrong on any platform. Every fix is platform-neutral; Linux behavior is unchanged except where noted. Also adds that environment's Windows setup script. Proved end to end on 2026-12-17 from that Windows cloud VM (egress 3.41.214.92 and .93, inside the allowlisted 3.41.214.64/26) with the service principal and `kvaisqa2` only: aistage-ais1 project 13 (`PD_SAGE_FOR_proj_20261214_pb2t`) pulled with `--force-export` in 2 min 34 s through Kyber's SQL-authentication import (framework 33.4 MB in 67 s, datasources and `FOR_13` in 28 s each), then the pull with `--skip-import` and the SAS copy of 5 containers (1,775 blobs, as on Linux). The first try on SQL Server 2022 failed: `FOR_13`'s `TargetEmbeddings` has a `VECTOR` column, which needs SQL Server 2025.

- skill `xpf-cloud-pull` v9 → v10: on a Windows Cursor cloud agent, `cloud_pull.ps1 -Platform auto` now uses Kyber's SQL-authentication import (`linux_import.py`, then the pull with `--skip-import`) instead of stopping, because xperiflow's Windows import adds a SQL firewall rule; `-Platform windows` still forces xperiflow's import and still stops on a cloud agent, and a Windows machine that is not a cloud agent is unchanged. On Windows it finds `sqlpackage.exe` in `environment/cloud_sync/bin`, PATH or `~/sqlpackage`, and copies its folder into the bin when that has none (Linux still links). `check_cloud_pull.ps1` makes the same choice, checks that `sqlpackage` and the SQL-authentication sysadmin, and WARNs when the local SQL Server is older than 2025. A failed `sqlpackage` import reports its `Error SQL…` lines instead of the last lines of the failing script. Fixes `cloud_pull.ps1` skipping `engine_pointers.py` after a Linux pull (a stale variable). `check_cloud_pull.ps1` looks for the Windows `sqlpackage` in `environment/cloud_sync/bin`, where `pull_from_cloud.py` looks, instead of `bin/` (a good `sqlpackage` there read as missing), and WARNs on one with no readable version. `cloud_pull.ps1` without `-Python` runs the pull with the `pyxperiflow` conda env (the active one, else `conda env list`, with each OS's interpreter path) before falling back to `python` on PATH with a WARN; an agent shell's first `python` is the base env, which can't import the pull. A `privatelink` CNAME no longer reads as public access being off: when `cursor-egress.json` records that the resource's public network allows the cloud-agent blocks or all networks, the line is OK; otherwise the WARN says how the first sign-in tells (40615 firewall, 47073 public access off). The resource-group WARN no longer states that the resources block public IPs. The four entry scripts carry `#Requires -Version 7`, so Windows PowerShell 5.1 stops with that instead of a parse error, and SKILL.md says `pwsh` is needed on every platform. Description still accurate.
- skill `os-test-ui` v4 → v5: new `scripts/synapse_path.ps1` picks the main Synapse checkout for `check_setup.ps1`, `stack.ps1` and SKILL.md's variables: `OS_TEST_UI_SYNAPSE`, else the first of `C:\dev\repos\ai-xperiflow\synapse`, `/agent/repos/synapse` and `C:\agent\repos\synapse` that holds a `package.json`, so a cloud agent's clone needs no variable on either OS. SETUP.md says how to start the Playwright MCP on a machine without Chrome (`--browser msedge` on Windows, `--browser chromium` on Linux). Description still accurate.
- skill `synapse-live-env` v2 → v3: `check` reports the first `node` on PATH and WARNs when it isn't 24, and `start` stops before `next dev` with the version, its path and how to put Node 24 first (nvm, or `C:\Program Files\nodejs` ahead of a Windows cloud VM's `C:\exec-daemon`, whose Node is 22). SKILL.md names both, says to run `live_env.ps1` with `pwsh` on Windows, and says "a background shell (tmux on Linux)" instead of a tmux session. Description still accurate.
- New `scripts/environments/forecast-react/setup-windows.ps1`, the Forecast React Windows environment's `install`/`start`/`check` script for environment.json (machine tools, SQL Server 2025 Developer from the ISO, upgrading an older default instance in place (2022 to 2025 took 4 min with logins and DBs kept), with mixed-mode authentication for Kyber's import, the `pyxperiflow` env with the `xperiflow` CLI, Synapse `npm ci`, Playwright Chromium from `cdn.playwright.dev`, and the secret-bearing `.env`/`.npmrc` at `start` only). Windows only: on any other OS it stops before doing anything.
- Tests: `-Platform auto` on Windows picking Kyber's import only on a cloud agent, the preflight's platform line on a Windows cloud agent, the `-Platform windows` refusal naming auto, a failed `sqlpackage` import naming its SQL error without the password, the Linux pull tests pinned to Linux behavior on any host, the Windows `sqlpackage` location, the `pyxperiflow` interpreter lookup through a stub `conda`, the private-endpoint lines for an unlisted and an allowlisted environment, live_env's Node check in `check` and `start` (the existing `start` test now stubs a Node 24), and the setup script parsing and refusing to run off Windows.

## 0.20.1

A team layer's or personal copy of os-test-ui could not find Kyber's Playwright preflight: step 2 and `check_setup.ps1` looked only for a kyber skill beside the copy, which exists only inside the Kyber plugin.

- skill `os-test-ui` v3 → v4: new `scripts/find_preflight.ps1` prints the path of `ensure_playwright.ps1` (or `.sh` with `-Shell sh`), looking in `-Kyber` (the run's `<kyber>`), then a kyber skill beside this one, then `$KYBER_HOME/kyber/skills/kyber` (default `~/.kyber/kyber`); with none it prints a FAIL line naming each folder and how to install Kyber. Step 2 and `check_setup.ps1` use it; `check_setup.ps1` reports a missing preflight as FAIL. SETUP.md says where it looks. Description still accurate.
- Tests: `tests/test_find_preflight.py` (the plugin's sibling, `-Kyber` winning, the clone fallback with an unfilled `<kyber>`, and the FAIL line).

## 0.20.0

Cloud pull on a Linux cloud VM, still without changing xperiflow, and no firewall rule from a cloud agent. xperiflow's import is Windows only (the Windows `sqlpackage.exe`, Windows authentication for the import, recovery, check and remap), so 0.19.2 stopped on Linux. Now Kyber imports the bacpacs itself over SQL authentication into SQL Server 2025 in Docker, then runs the pull with `--skip-import`. Tried on a Cursor cloud VM on 2026-12-17 in a restricted-egress environment, whose NAT IPs the SQL servers refuse (40615), so against a two-server fixture with the aistage-ais1 names and a foreign login SID. Kyber's import ran end to end (reuse of the work-folder bacpacs, backup and drop, import, `sa` ownership, remap, SIMPLE, warm-up in 12 s), and the pull with `--skip-import` reached its engine-config step (the fixture has no EngineConfig rows). Real aistage-ais1 blobs (one project container, 5,504 files, 30.4 MiB) copied into Azurite. During one test run, xperiflow's `TemporaryFirewallRule` was reached from the old fallback and Azure refused it (`AuthorizationFailed`, no rule created); that fallback is gone. Also corrects 0.19.2: Azurite 3.38 accepts the sv 2026 SAS when started with `--skipApiVersionCheck`; it is azcopy's service-to-service copy into Azurite that fails (404). Proved end to end on 2026-12-17 from an unrestricted-egress Cursor VM (egress in 3.41.214.64/26) with the service principal only: aistage-ais1 project 13 (`PD_SAGE_FOR_proj_20261214_pb2t`; bacpacs 33.4 MB framework, 1.8 MB datasources, 1.2 MB `FOR_13`; 1,775 blobs, 37.5 MB in 5 containers) pulled in 2 min 50 s (1 min 43 s on a second full run with `--force-export`), and `GET /tsf/v1/projects` on xperiflow's Docker stack lists it. That run found the engine could not open the project: `Project.DatabaseResource` named the host's `localhost,14330` (or stayed on the cloud's `sql-ds-aistage-ais1`), so project reads failed with HYT00 after 120 s; `engine_pointers.py` fixes it.

- skill `xpf-cloud-pull` v8 → v9: `cloud_pull.ps1` gains `-Platform auto|windows|linux` and `-SqlPackage` (replacing `-AllowNonWindows`). On Linux it finds the Linux `sqlpackage`, links it as `bin/sqlpackage.exe` for the pull's tool check, runs the new `scripts/linux_import.py`, then the pull with `--skip-import`. `linux_import.py` reuses the checkout's `load_sync_config`, bacpac cache, `export_bacpac`, `remap_datasenseprocess_user`, `set_simple_recovery` and `warm_up_database`, swapping in a SQL-authentication `pyodbc` for their `Trusted_Connection` strings. It takes each bacpac from the work folder, today's cache or a fresh export, backs up and drops each local DB on the SQL Server, imports in parallel, sets `sa` as owner and remaps. It refuses project DBs not named `FOR_<id>` and masks both passwords. On a cloud agent (`CLOUD_AGENT_*`, `/agent/repos`, `KYBER_CLOUD`) Kyber never adds a firewall or network rule. `cloud_pull.ps1` stops before a Windows import and before a pull with no storage SAS, and a 40615 stops with the IP Azure saw, the allowlist message and the runbook. When the process environment overrides `.env`'s local target (`*_DATABASE_RESOURCE`, `*_DATABASE_SCHEMA`, `AZURE_STORAGE_CONNECTION_STRING`, `SITE_NAME`), the pull gets `.env`'s values, with a WARN; a cloud VM's environment secrets did this and sent the pull's session to a Windows host. `cloud_storage_copy.ps1` stages an emulator destination on disk (download, then `--from-to=LocalBlob` upload). After the pull on Linux, the new `scripts/engine_pointers.py` points each pulled project's `Project.DatabaseResource` and its `SqlServerDataSource` inputs at the SQL server in the checkout's `container.env` (xperiflow's Docker stack, `sql-server,1433`) when it differs from `.env`'s; with no `container.env` it changes nothing, and a `--skip-import` rerun applies it again. `check_cloud_pull.ps1` gains `-Platform`, Linux `sqlpackage` and SQL-authentication sysadmin checks, a FAIL for an empty part in `AZURE_STORAGE_CONNECTION_STRING`, the shadowed-target WARN, and an OK firewall line on a cloud agent. README and the runbook note that restricted-egress environments egress from NAT IPs outside the allowlist. Description updated. <!-- pragma: allowlist secret -->
- skill `os-bug-repro` v8 → v9: the project tier runs on Linux through Kyber's import; on a cloud agent it never adds a firewall rule, and a 40615 drops to the live or sim tier. Description still accurate.
- skill `os-test-ui` v2 → v3: runs on Linux. `check_setup.ps1` uses `[Environment]` for the user and local app data, finds `python3`, accepts the `~/.nvm` Node 24 that `stack.sh` uses, and lists ports without `Get-NetTCPConnection`. `stack.sh` uses plain `tmux` when the portal config is absent and stops with a hint when there is no Node 24. SKILL.md and SETUP.md say how to run it with `pwsh` on Linux. Description still accurate.
- Tests: `tests/test_engine_pointers.py` (projects and SQL inputs moved, a project with no framework row, only the differing pointer, the engine target from its env file, no `container.env`); `cloud_pull.ps1` on Linux with and without `container.env`, and on Windows. `tests/test_linux_import.py` (step order, skip flags, dry run, a non-`FOR_<id>` name, 40615 stopping with the IP and runbook and no rule, reuse of local bacpacs when the cloud refuses, aggregated import failures, the SQL-authentication swap and its restore, the bacpac source order). `cloud_pull.ps1`: the Linux plan with `--skip-import`, a `sqlpackage` already in the checkout, no `sqlpackage`, a failed import, an Azurite destination staged on disk, the cloud-agent guards (Windows import, no SAS, Linux with a SAS), and `.env`'s target winning over the environment. `check_cloud_pull.ps1`: the cloud-agent firewall line and the trailing-semicolon FAIL.

## 0.19.2

One-command cloud pull, without changing xperiflow. A cloud-agent pull used to need two manual steps: xperiflow's pull with `--skip-container-copy`, then `cloud_storage_copy.ps1` with the storage SAS. Copying to a folder also missed what the pull expects: with `--skip-container-copy` it still rewrites each SystemInfo `container_name` to the local site hash, so the blobs must land in those local containers. Tried from a Cursor cloud VM on 2026-12-17: the SAS came from `kvaisqa2` under the service principal, and two small aistage-ais1 containers (11 blobs, 886 KB) copied with it to a folder. Against Azurite, the local mode created the containers, minted their SAS and called azcopy; the copy itself was refused, because Azurite 3.38 rejects the SAS that current `az` and the Azure SDK mint (sv 2026), including the SDK xperiflow uses.

- skill `xpf-cloud-pull` v7 → v8: new `scripts/cloud_pull.ps1`, the pull's entry point (new step 6). When `CLOUD_STORAGE_SAS_<ENV>` or `kvaisqa2` `CLOUD-STORAGE-SAS-<ENV>` resolves (the vault copy checked by id), it runs `pull_from_cloud` with `--skip-container-copy`. Then the new `scripts/pull_containers.py`, run with the pull's Python, lists the containers the pulled SystemInfo rows name, using the checkout's own `load_sync_config`, `discover_systeminfo_containers` and `compute_site_hash`, mapping a local-hash row back to its cloud name and a cloud-hash row forward. `cloud_storage_copy.ps1` copies each container into its local container. With no SAS, the pull runs unchanged. Pull flags pass through; with `--skip-container-copy`, `--copy-via-caller-vm` or `--dry-run`, Kyber copies nothing. A malformed SAS, a refused environment, a missing `.env.cloud.<env>` or a non-Windows machine stops before the pull (`-AllowNonWindows` overrides the last). A failed copy says to rerun with `--skip-import`. `cloud_storage_copy.ps1` gains `-Xperiflow` and `-LocalContainer`: the destination is `.env`'s storage account (its `BlobEndpoint` when set, with `--from-to=BlobBlob` for an emulator), the container is created when missing, and a 12-hour SAS is minted from `AZURE_STORAGE_CONNECTION_STRING` through the process environment. Both SAS tokens and the account key are masked. It also splits a comma list passed through `pwsh -File`, and reports azcopy's own error line instead of blaming the cloud account. SKILL.md, README ("The pull's own Azure steps", "Storage SAS") and the runbook no longer say an xperiflow change is needed. The Windows-only limit names what needs Windows and points Linux to the live environment tier. Description updated.
- skill `os-bug-repro` v7 → v8: the project tier runs the pull with `cloud_pull.ps1`, which copies blobs with the SAS when one resolves. On Linux it uses the live environment tier for a Synapse or frontend bug in the live map, else the sim tier. Description still accurate.
- Tests: `cloud_pull.ps1` against a stub xperiflow checkout (stub `pull_from_cloud`, `config` and `storage_copy`): the SAS path (`--skip-container-copy`, cloud-to-local pairs, created containers, no token or key printed), the no-SAS path, the vault SAS checked by id and read only by the copy, a failed pull, pass-through of the pull's own storage flags, a dry run, a resume with cloud-hash and unknown rows, a failed copy, a bad SAS, the Linux gate and the QA gate. `cloud_storage_copy.ps1` with a comma list through `pwsh -File`. The stub `az` gains `storage container create` and `generate-sas`.

## 0.19.1

Cloud agents' Azure access, after Ben opened aistage-ais1 and aisqa2-ais2 to Cursor cloud agents on 2026-12-17. Current agents egress from four anyrun `/26` blocks (`cursor.com/docs/ips.json`), now allowed on both SQL servers, `sgdsaisqa2ais2` and the vaults `kvaisqa2`, `kv-cust-aistage` and `kv-cust-wandb1`. The service principal reads the SQL logins, the OIS client secrets and read/list storage SAS tokens from copies in `kvaisqa2`, so no role assignment is needed. The role grants that only an Owner or User Access Administrator can make stay optional.

- skill `xpf-cloud-pull` v6 → v7: new `cursor-egress.json` (the allowlisted blocks and the resources that allow them) and `scripts/CursorEgress.psm1`. The preflight prints this machine's egress IP, flags an IP outside the blocks (naming a legacy cluster from the live list), and WARNs when the published blocks change. Each storage and vault denial names its fix by error code: 403 `AuthorizationPermissionMismatch` is a data role, `AuthorizationFailure` a storage network rule, `ForbiddenByRbac` a vault role (Owner or User Access Administrator), `ForbiddenByFirewall` the vault network, and 40615 the SQL firewall. A new OAuth storage probe replaces the role listing. The storage SAS comes from `CLOUD_STORAGE_SAS_<ENV>`, then `kvaisqa2` `CLOUD-STORAGE-SAS-<ENV>`, then OAuth, and is never printed. The preflight checks its shape and probes it; for the vault copy it checks the id only. New `scripts/cloud_storage_copy.ps1` copies containers with azcopy using that SAS, or OAuth, and masks the token (xperiflow's pull doesn't read the SAS yet). `environments.json`: aistage-ais1's SQL login points at the `kvaisqa2` copies (`AISTAGE-AIS1-SQL-USER` / `-PASSWORD`), with `kv-cs-aistage-ais1` tried next; its database names are confirmed. README gains "Cloud agents: network and roles" and "Storage SAS". New `references/azure-access-setup.md`, the runbook for onboarding a QA environment (egress ranges, IP rules and limits, device-code sign-in and sign-out, access policy vs RBAC, SAS, secret copies, verification and error codes, rotation). Description still accurate.
- skill `synapse-live-env` v1 → v2: the `OIS_CLIENT_SECRET_<KEY>` Cursor secret is the documented primary path. The vault fallback tries the `kvaisqa2` copy `OIS-CLIENT-SECRET-<KEY>` first (new `copyVault` / `copySecret` defaults), then the entry's vault. `check` prints the egress IP against the allowlisted blocks, and vault errors separate `ForbiddenByFirewall`, `ForbiddenByRbac` and a missing access policy. Map: `XF-SYNAPSE-SECRET` confirmed in `kv-cust-aistage`, with the vaults' network open to the blocks. Description still accurate.
- skill `os-bug-repro` v6 → v7: the live tier's fallback names the `kvaisqa2` copy, and a pointer to the runbook and the egress check. Description still accurate.
- Tests: egress inside each block, outside the blocks (legacy cluster, no live list), a non-Cursor IP, rotated blocks; the storage probe's data-role and network messages; vault `ForbiddenByFirewall` and `ForbiddenByRbac`; SAS shape, probe, rejection and the vault copy by id; `cloud_storage_copy.ps1` with the variable, the vault SAS, OAuth fallback, a denied vault, a failed copy, the QA gate and bad container names, never printing the token; live_env's `kvaisqa2`-then-own-vault order, egress line and primary-path messages.

## 0.19.0

Live environment repro, from Ben's idea and his wandb1/ais3 setup: when a bug ticket names an internal environment, point a local Synapse at that environment's live XperiFlow backend instead of pulling the project down, have a person sign in once, and let the agent drive Synapse there. Ben asked for ai-stage first. Both environments were tried from a Cursor cloud VM on 2026-12-17. Each backend answers 200, its OIS has the `xperiflow.synapse` client and accepts the localhost callback, and Synapse started by the script reaches the OIS sign-in page. The cloud agents' service principal gets a 403 on both vaults (`kv-cust-aistage`, `kv-cust-wandb1`), so the OIS client secret needs a Cursor secret or a role grant.

- skill `synapse-live-env` v1: added. `live-environments.json` holds `aistage-ais1` (application `Production` from AIENG-31821, appUniqueId to be discovered) and `wandb1-ais3` (from Ben's handoff), with `defaults` so an entry needs only `kind`, `site` and `instance`, and `confirmed` and `unverified` lists. `scripts/live_env.ps1` (and `live_env.sh`, which installs pwsh on Ubuntu when missing) does `check` (read-only: backend welcome page, OIS well-known, OIS client and redirect, vault access for existence only, checkout), `setup` (OIS client secret from `OIS_CLIENT_SECRET_<KEY>` first, else the vault; backs up `.env.local`; writes the mapping through `SYNAPSE_LOCAL_MAPPING_PATH`, or into the dev fixture on older branches; writes `.env.local` with explicit blanks for `ONESTREAM_CLOUD_SITE_ORIGIN`, `SYNAPSE_REQUIRE_APPLICATION`, `AZURE_STORAGE_*`, `OIS_TOKEN_URL` and `DASH_BASE_URL`), `start` (removes every variable `.env.local` sets from the process, clears `.next`, `next dev --experimental-https -p 3000`), `sign-in`, `discover` and `restore`. `scripts/sign_in.mjs` opens a visible Chromium on the desktop for a person, or signs in a native OIS test account from `LIVE_ENV_USERNAME_<KEY>`/`LIVE_ENV_PASSWORD_<KEY>`, and saves `storage-state.json` without the stale `synapse-application` cookie; `--probe` screenshots the OIS page. `scripts/discover_app.mjs` decrypts the saved session with `AUTH_SECRET` and runs Synapse's own `platformLogon`, `openApplicationWithPlatformToken` and SessionInfo parser (through jiti) against the environment's site, then writes the AppUniqueID into the mapping. `references/sign-in.md` compares the sign-in options.
- skill `os-bug-repro` v5 → v6: a new **live environment** tier, the default for a Synapse or frontend bug whose environment is in `synapse-live-env`'s map. The project tier (cloud pull) stays for bugs that need backend or data changes locally. Adds rules for the live tier (QA and internal only, no destructive actions, backend fixes verified on another tier, when to fall back), and the restore at clean-up. Description updated.
- extension `base/diagnosing-bugs` v1 → v2: the live environment tier in the real-data order, the evidence rule and the no-loop rule. Description updated.
- Tests: `tests/test_live_env.py`. pwsh: setup and restore (path and fixture styles, byte-identical restore, the first backup kept across environments), the secret from the variable, the vault, the service principal or a 403, refused environments, offline and vault-existence checks, `start` removing injected variables, the bash entry point, and the shipped map. Node, when `KYBER_TEST_SYNAPSE` names a checkout with `node_modules`: `discover` against a fake platform, and `sign_in` dropping the `synapse-application` cookie against a fake Synapse.
## 0.18.5

Cloud-pull values discovered admin-free. Ben asked for every `CLOUD_*` value to be found for whichever QA environment a ticket names, without asking an Azure admin for Reader or a vault role, instead of per-environment Cursor secrets or committed values. Any `<env>-ais<N>` environment now works without an `environments.json` entry and without any management-plane grant.

- skill `xpf-cloud-pull` v5 → v6: new `scripts/CloudPullDiscovery.psm1`, shared by both scripts. The seven non-secret keys come from OneStream's naming conventions (onestream-python `AzureConventions`, xperiflow `cloud_topology.py`): SQL server `sql-ds-<env>-<instance>`, resource group `rg-ds-<env>-<INSTANCE>`, framework and datasources databases, storage `sgds<env><instance>`, site `<env>.onestreamtest.com-<INSTANCE>`, and the single subscription the principal can see. They are confirmed live by DNS (`sql-ds-...database.windows.net` and `<env>.onestreamtest.com`), needing no Azure role; an undeployed name fails on DNS, and a `privatelink` host WARNs that a public-IP pull may not reach it. A Reader role, when the principal has one, drives an optional Resource Graph query (`az rest`, no CLI extension) that only corrects a renamed resource and reads the `SiteName` tag. The SQL login comes from a Cursor `CLOUD_SQL_USER`/`CLOUD_SQL_PASSWORD` pair (admin-free), else Key Vault (the map's vault hint, then `kv-cs-<env>-<instance>`, then `kv<env>`), else a human's own login with the new `-HumanLogin` switch. A `CLOUD_*` environment variable still wins, then a pinned map value. The QA gate refuses non-`qa` entries, `prd<N>` instances, production- or customer-looking names, and any `SiteName` off `onestreamtest.com`; an unmapped environment passes when `<env>.onestreamtest.com` resolves or a `SiteName` tag shows it is internal. A vault 403 names three admin-free fixes (the Cursor pair, `-HumanLogin`, or the vault id/subscription for an admin) and the optional grant. `environments.json` is reduced to hints (kind, vault and secret names); no committed values or subscription IDs. README gains "Where each value comes from", "SQL login", "The pull's own Azure steps", "The QA gate" and "Azure roles (optional)". Description updated.
- skill `os-bug-repro` v4 → v5: the project tier's config is discovered admin-free, and a denial names the admin-free fix (description still accurate).
- Tests: the stub `az` is now Python with `az` and `az.cmd` wrappers, plus a DNS stub (`STUB_DNS`), so the suite runs on Windows without Azure or the network. New tests cover admin-free convention discovery, an unmapped environment confirmed by onestreamtest.com DNS, an undeployed environment failing on DNS, a private-endpoint WARN, the Resource Graph override of a renamed resource, the customer-domain refusal, the 403 admin-free fix message, `-HumanLogin`, vault fallback, overrides over discovery, the another-environment guard, and QA-gate refusal before any Azure call.

## 0.18.4

Cloud-pull values from the Cursor environment. Ben chose one Cursor environment per QA environment (aisqa2, ai-stage), each holding its own `CLOUD_*` values as Cursor secrets; the subscription ID is never committed.

- skill `xpf-cloud-pull` v4 → v5: `cloud_pull_secrets.ps1 write` takes each `CLOUD_*` key from the machine's environment first, then `environments.json`, then the entry's Key Vault (SQL login only), and signs in to Azure only when the vault is needed. A null `CLOUD_AZURE_SUBSCRIPTION_ID` in the map no longer blocks when the variable is set. Both scripts stop when the environment's `CLOUD_SQL_SERVER` is not the entry's (variables for another environment). `check_cloud_pull.ps1` reports each key's source and checks vault access only for secrets not already set. aisqa2-ais2 and aistage-ais1 keep the subscription null, with a `todo` pointing at their Cursor environment. README documents which keys to set per Cursor environment (description updated).
- Tests: environment-first precedence, a null map subscription finished by the environment, no vault read or sign-in when the SQL login is set, the another-environment guard, and that the shipped map never holds a subscription ID.

## 0.18.3

ai-stage as a cloud-pull source. Ben chose to treat it as QA (`kind: qa`, no new kind): it is an internal `onestreamtest.com` test site.

- skill `xpf-cloud-pull` v3 → v4: `environments.json` adds `aistage-ais1`.
  - Server `sql-ds-aistage-ais1.database.windows.net`, plus vault `kv-cs-aistage-ais1` with secrets `XPERIFLOW-SQL-USER` / `XPERIFLOW-SQL-PASSWORD`, both from onestream-python PR #710 and AIENG-32156.
  - Schemas `sqldb-ds-AIS1-framework` / `-datasources`, site `aistage.onestreamtest.com-AIS1`, storage `sgdsaistageais1` and resource group `rg-ds-aistage-AIS1` come from naming conventions. They are listed under a new `unverified` field that the scripts ignore.
  - The subscription ID stays TODO, so the scripts refuse the entry until it is set.
  - README: the access note for the new vault, the `unverified` convention, and the open items (description still accurate).
- Tests: `test_the_shipped_map_has_aisqa2_on_kvaisqa2_and_marks_the_rest` also pins the aistage-ais1 vault, secret names and QA kind.

## 0.18.2

Cloud-pull secrets come from Azure Key Vault, per Ben's choice, without changing xperiflow's `xpf-cloud-pull`. A committed environments map (`skills/xpf-cloud-pull/environments.json`) holds each QA environment's non-secret values and its vault and secret names. `scripts/cloud_pull_secrets.ps1 write` signs in (a service principal from `AZURE_CLIENT_ID`/`AZURE_CLIENT_SECRET`/`AZURE_TENANT_ID`, else the developer's own `az login`), reads the secrets with `az keyvault secret show`, writes `.env.cloud.<env>` printing key names only, and `remove` deletes it after the pull. aisqa2 needs no new vault entries: `kvaisqa2` already holds `PRD1SQLUser` and `PRD1SQLPassword`, shared by every aisqa2 instance (Confluence how-to).

- skill `xpf-cloud-pull` v2 → v3: new step 4 writes and removes `.env.cloud.<env>` from Key Vault. The preflight is map-driven: it checks the environment is in the map, QA and finished, and tells `already has read access` (no admin action) apart from a 403 (ask an admin for Key Vault Secrets User on the vault). It signs in the service principal when no `az login` is in place. `environments.json` ships `aisqa2-ais2` on `kvaisqa2` (subscription ID still TODO) and TODO entries for `xpfwtest` and `stulab26-ais1`. `README.md` covers admin setup: the 403-only role grant, a service principal, audit logs, and adding an environment. Description updated.
- skill `os-bug-repro` v3 → v4: the project tier takes the environment from the ticket and gets `.env.cloud.<env>` from `xpf-cloud-pull` step 4; a missing or non-QA entry stops the tier, and a 403 names the role (description still accurate).
- Tests: `tests/test_check_cloud_pull.py` adds a stub `az` and a test map (read access vs 403 in the preflight; write, remove and service principal sign-in and sign-out; 403, missing secret, missing, non-QA and unfinished entries; a file Kyber didn't write is never touched; the shipped map).

## 0.18.1

fix-bug's project-tier repro helps a developer set up the cloud pull correctly. A read-only preflight, `skills/xpf-cloud-pull/scripts/check_cloud_pull.ps1`, checks each prerequisite in the Confluence how-to "(XPF) How-to: Use xpf-cloud-pull skill" (page 2908880901, version 9): Windows, the xperiflow checkout and its framework version, `sqlpackage` 170.3.93.6+ in `bin\`, `az`, `azcopy`, `sqlcmd`, `.env`'s `FRAMEWORK_DATABASE_RESOURCE`, the nine `CLOUD_*` keys of `.env.cloud.<env>` (case of `CLOUD_SITE_NAME`, `sgds<env><instance>` storage name), disk, `az login`, key vault `kvaisqa2`, resource group, storage access, public IP and local SQL Server. Each gap prints its fix, or an `ASK` for the user, and the page link. It never prints a value.

- skill `xpf-cloud-pull` v1 → v2: step 3 runs the preflight and brings each `FAIL` fix and `ASK` question to the user before following xperiflow's own skill; warns that `-v` logs hold the storage key; links the how-to's Pitfalls and the xperiflow pitfalls worklog. Description says it checks prerequisites.
- skill `os-bug-repro` v2 → v3: the project tier runs the preflight first; the config-files bullet now matches the how-to (`.env.cloud.<env>` template keys, `.env`'s `FRAMEWORK_DATABASE_RESOURCE` with Windows authentication, `kvaisqa2` credentials) instead of pointing `.env` at the Docker SQL, which the Windows-authentication import can't use (description still accurate).
- Tests: `tests/test_check_cloud_pull.py` (pwsh, `-Offline`: a complete file passes with no value printed, missing keys and key vault placeholders, credentials outside `aisqa2`, site name case and storage name, missing file, no checkout).

## 0.18.0

UI proof installs Playwright when it's missing instead of skipping the proof. A new preflight, `skills/kyber/scripts/ensure_playwright.sh` and `.ps1`, finds Playwright for a folder (its installed copy, else the version its `package-lock.json` or `package.json` pins, else latest), installs a missing package into a cache outside the repo (`KYBER_PLAYWRIGHT_HOME`, default `~/.cache/kyber-playwright` or `%LOCALAPPDATA%\kyber-playwright`; `--install-here` only for a folder Kyber owns), installs Chromium (`--with-deps` on Linux with root or passwordless sudo), launches it once, and prints `PLAYWRIGHT_DIR=`. When it can't, it stops with `Not ready` and the reason (no network, no permission or sudo, disk full, missing system libraries). `--check` only detects.

- skill `kyber` v12 → v13: the `ui-proof` base fallback runs the preflight before a Playwright capture and reports its reason on `Not ready` instead of skipping the proof; adds the preflight scripts (description still accurate).
- skill `os-test-ui` v1 → v2: step 2 runs the preflight on the harness before every run (`-InstallHere`, or `ensure_playwright.sh --install-here` on a Linux VM) and stops on `Not ready`; `check_setup.ps1` reports the harness and Chromium through the preflight's read-only `-Check`; SETUP.md says what the preflight needs (description still accurate).
- skill `os-bug-repro` v1 → v2: section 4 runs the preflight on the Synapse worktree before the red spec, using the worktree's pinned version, and stops on `Not ready` (description still accurate).
- Tests: `tests/test_ensure_playwright.py` (bash and pwsh: check mode installs nothing, lockfile and `package.json` pins, a copy installed in the repo, no-network and no-permission failures leave the repo untouched).

## 0.17.0

The OneStream UI proof and bug-repro set, shipped in the base at the maintainer's request as well as in the OneStream layer (`bdegrieckonestream/Kyber-OneStream` at `2989b97`, with the Synapse PR #352 screenshot fixes). The base `ui-proof` fallback is unchanged; the README shows how to fill the slot with `os-test-ui`.

- skill `os-test-ui` v1: added. The layer's copy with `origin: kyber` and its description quoted (the original was not valid YAML). Steps 1 to 13 moved verbatim to `references/procedure.md` so the body fits Kyber's 4,500-token limit; `SKILL.md` keeps the guardrails, variables, checklist, limits and file map.
- skill `os-bug-repro` v1: added. Paths point at Kyber's `os-test-ui` and `xpf-cloud-pull`.
- skill `xpf-cloud-pull` v1: added. A pointer to xperiflow's own `.claude/skills/xpf-cloud-pull/SKILL.md` (at `cc56dbc` when this was written), since the pull is code in that repo (`environment/cloud_sync/`), plus Kyber's QA-only, ask-before-firewall and Windows-only limits.
- extension `base/diagnosing-bugs` v1: added. For a Synapse or Xperiflow bug, Phases 1 and 2 build the loop on the surface `os-bug-repro` brings up; other bugs follow `diagnosing-bugs` alone.

## 0.16.0

From the OneStream Teams bug-repro work (QA posts a ticket with its project and environment; a Cloud Agent reproduces and fixes it). The team-specific half (pulling the project from the team's cloud environment, the Synapse stack) lives in the OneStream layer.

- playbook `fix-bug` v1 → v2: step 2 reproduces on the environment and data the bug was reported on whenever they can be reached, with a mocked or fake backend as the last resort that its evidence names, and saves a screenshot of a browser UI bug once the loop goes red; step 6 captures the same screen once it's green, and the pair goes to the PR through `open-pr` step 5. Description updated to say so.

## 0.15.0

Two defects from the Synapse PR #352 run (feedback `2026-12-16-pr-screenshots-posted-as-agent-only-links` and `2026-12-16-verification-screenshots-captured-dropdowns-mid-animation`): PR screenshots reached reviewers as links they couldn't open, and the screenshots caught menus mid-animation on unreadable data. The team-specific half (the `ui-proof` fill's capture helper and seed data) goes to the team layer.

- playbook `open-pr` v1 → v2: PR media never goes through the run's PR tool. Step 5 posts it with `gh pr comment --attach` under the user's token, checks the comment's `body_html` for one `<img` per image, and hands the files and command to the coordinator or user when `gh` is read-only (a cloud worker), instead of inventing another host (description still accurate).
- skill `kyber` v11 → v12: the `ui-proof` base fallback captures only after the UI has settled (no animation running, menus fully visible), on readable seed data, and the agent looks at each image before it goes into a PR (description still accurate).

## 0.14.1

Requirements for three ideas from the ADLC comparison, as docs. No skills, playbooks, scripts or config changed.

- Design docs: the ADLC requirements worklog (`docs/worklog/2026-12-15-adlc-requirements/`: grill, requirements, index), ADR-0007 (opt-in, fail-closed `drive-to-green`; a `ci-status` slot; amends ADR-0006's slot list) and ADR-0008 (setup reports post-PR tool readiness and never stores secrets), both Proposed. `AGENTS.md` glossary adds Drive-to-green, Post-PR tools and Design signal.

## 0.14.0

Kyber works from skills synced to a Cursor Cloud Agent VM (Settings > Skills > Sync), and a person's setup is honored there. The synced `.plugin-root` names a folder on the person's machine and the VM has no `~/.kyber`, so `/kyber` couldn't find its plugin root or its config.

- skill `kyber` v10 → v11: on a cloud VM `<root>` comes from `kyber_config.py where`. A run with no config found there says so once and runs setup in the session (it never carries on silently on defaults, and never stops). A role with no available model runs on `inherit-parent` with a warning. `references/setup.md` gains a "Cloud Agent VMs" section (root lookup, config sources and their order, setup in the session, fallbacks) and a "Publish for cloud runs" setup step; the setup form offers a fallback model per role.
- skill `kyber-help` v2 → v3: tells a cloud run to take the plugin root from `kyber_config.py where`.
- `kyber_config.find_plugin_root()`: when `.plugin-root` names a folder that isn't there (or no clone sits beside the skill) and the run is on a cloud VM, it uses `KYBER_CLONE`, a Kyber checkout in the workspace, `~/.kyber/kyber`, or clones Kyber into `~/.kyber/kyber` (`git`, then `gh`, then a token); a failed clone exits with what to do. Off the cloud a bad pointer still stops with the install-skills fix.
- Config sources, lowest priority first: `~/.kyber/config.json`; your config repo's `config.json` (cloud runs, or wherever `KYBER_CONFIG_REPO` is set; named by `KYBER_CONFIG_REPO`, the `.config-repo` file in the kyber skill, or `<GitHub login>/kyber-config`); the workspace repo's `.kyber/config.json`. They merge key by key. An unreadable or schema-breaking config repo or repo file is skipped with a warning; `~/.kyber/config.json` still stops a run when invalid. A local run with none of the other two is unchanged.
- `kyber_config.py`: `where` (root, version, cloud, config files in force, the workspace repo); `export --repo-dir | --config-repo [--create] [--push]` publishes `~/.kyber/config.json` (commits locally, pushes only with `--push`); `setup --repo DIR` writes `DIR/.kyber/config.json` and reports `persists` and a `note`; on a cloud VM setup asks only about roles the user set; `resolve` prints a `config:` line and warns when a cloud VM has no config; a read-only home on a cloud VM falls back to a temp folder.
- Models: a role takes a slug or `{"prefer": [slug, ...]}` (schema `modelChoice`; `setup --role 'role=a|b|auto'`). The first slug the session offers wins. With none, a single role runs on `inherit-parent` and a panel drops that member (`inherit-parent` when the panel empties), each with a warning, instead of passing an unavailable slug on. Roles you set are still used as written, and blocked slugs are skipped for the next candidate.
- `kyber_install.py update` re-syncs copied skills only when their `.plugin-root` names the clone it just pulled; `add-layer` reads only your own config.
- `scripts/install-skills.sh` and `.ps1` keep the kyber skill's `.config-repo` file across reruns and set it from `KYBER_CONFIG_REPO`.
- Tests: `tests/test_cloud.py` and `tests/test_cloud_config.py` (root lookup order, clone and its failures, config precedence, config repo pull and failure, export and push, no-config warning, setup on a cloud VM, fallbacks, schema parity); the existing tests set `KYBER_CLOUD=0`.

## 0.13.2

The router skill fits Cursor's skill size limit. Cursor flags a skill body over about 5,000 tokens with a "Too long" badge in Customize > Skills (the description limit is 1,024 characters). Of Kyber's 56 skills only `kyber` was over: about 5,200 tokens. No skill description was near the description limit (the longest is 527 characters).

- skill `kyber-help` v2: points at the folder `<kyber>/.plugin-root` names when it finds the plugin root (see 0.13.0).
- skill `kyber` v10 (from v8 on main): the plugin root can also come from `<kyber>/.plugin-root` (0.13.0). Setup and Update moved to `references/setup.md`, and the `/kyber feedback` steps to `references/feedback.md`, both in the skill folder and read on demand; the body drops to about 3,800 tokens. Nothing else changed in how a run works.
- `scripts/check_items.py`: fails a skill whose `name` is over 64 characters, `description` over 1024, or body over an estimated 4,500 tokens; `tests/test_checks.py` covers each. `README.md` lists the check.

## 0.13.1

Install-skills diagnostics. Ben's `/kyber` didn't appear after a clean copy, and nothing told him why. No skill or playbook changed.

- `scripts/install-skills.ps1`, `scripts/install-skills.sh`: every run ends by checking the copies the way Cursor's docs say it reads them (SKILL.md in its own folder, `name` equal to the folder, a description of at most 1024 characters, no byte order mark) and prints the folder and the fresh-start steps (fully quit, reopen, new chat). `-Check` / `--check` (`KYBER_CHECK=1`) does only that, without pulling or copying.
- `README.md`: "If `/kyber` doesn't show up after the install", a short ordered list: fresh start, Customize > Skills, the check, which window (WSL, SSH, Cloud Agents), settings, `~/.agents/skills`.
- `tests/test_install_skills.py`: the check passes after an install and reports a skill without frontmatter, a name that doesn't match its folder, and a missing file.

## 0.13.0

Kyber without the plugin system, for teams whose admin blocks plugin imports. `scripts/install-skills.ps1` and `scripts/install-skills.sh` keep one full clone and copy the skills into `~/.cursor/skills`, where Cursor loads them on its own. The plugin route is unchanged.

- skill `kyber` v8 → v9: the plugin root is `<kyber>/../..` unless `<kyber>/.plugin-root` names a clone (a copied install), written `<root>` in the Feedback section; **Update** says it re-syncs copied skills after the pull.
- skill `kyber-help` v1 → v2: the same `.plugin-root` rule for its plugin root.
- `scripts/install-skills.ps1`, `scripts/install-skills.sh`: clone or pull Kyber, copy each `skills/<name>/` into `~/.cursor/skills` with a `.kyber-managed` marker (unmanaged folders are skipped, retired managed ones removed), write `.plugin-root` into `kyber` and `kyber-help`, optionally copy the start rule into one repo's `.cursor/rules`, and warn about a leftover plugin clone or a pstack plugin.
- `skills/kyber/scripts/kyber_config.py`: `PLUGIN_ROOT` follows `.plugin-root` when present (`find_plugin_root`), and stops with a fix when it names a folder that isn't a clone. `kyber_run.py` and `kyber_retro.py` use it.
- `skills/kyber/scripts/kyber_install.py`: `update` re-syncs copied skills after the pull (`copiedSkills`, `resync` in its JSON).
- `tests/test_install_skills.py`, `README.md`: the new route and its tests.

## 0.12.0

The retro playbook (phase 7). Feedback and usage now feed back into Kyber, its team layers and the user's own setup, through draft PRs a person approves. The retro reads the records folders, never the plugin's own `feedback/` or `usage/`; sends each change to the repo that owns the item; and writes its bottleneck report into the records folder. It wires in no personal or team skill and ships no seeded output.

- playbook `retro` v1: added, in `skills/kyber/playbooks/retro/`. Collects run records into the run block's records folder, clusters open feedback from every records folder (the run block's, `~/.kyber/records`, each loaded layer's) into one batched proposal (one form at the spec stop), names each cluster's owner (base, a layer, or personal), and opens one draft PR per owner repo; personal changes are made in place. Regenerates `BOTTLENECKS.md` in the records folder, tags items unused for 60 days deprecated in their owner's folder, proposes check-in loosening only from checkpoint outcomes and only in the user's own config, then closes the entries each PR addresses where they live. Bottleneck entries never become changes, and nothing is disabled or deleted.
- skill `kyber` v7 → v8: `/kyber retro` routes to the retro playbook, and the **Playbooks** table lists `retro`. Deprecated skills still load and are recorded as usual. The run record attached to a PR is unedited and in full, which a cloud run must do. `principle-drift` entries cite a name from `PRINCIPLES.md`.
- `skills/kyber/scripts/kyber_retro.py`: `collect` (run records from PRs via `gh`, from files, and finished runs in `~/.kyber/runs`; skips what any records folder holds), `report` (records folders read, clusters with owners, bottlenecks, unused items, loosening evidence, proposals by owner), `bottlenecks` (refuses a path inside the plugin), `deprecate` (base skills and resolved extensions, in their owner's folder; adds `metadata.deprecated` and bumps `kyber-version`; `--lift` removes it), `close`. Resolves the same config as the run block; `--kyber` names the base plugin and `--records` overrides the records folders. Standard library only.
- `skills/kyber/scripts/kyber_run.py`: the run record's Markdown carries a searchable marker line and embeds each feedback entry's text, so a cloud run's PR holds everything the retro collects. `append_usage_row` is split out for reuse.
- `skills/kyber/scripts/kyber_records.py`: a standard-library reader for feedback entries (`read_entry`), and `principle` checked against `PRINCIPLES.md`.
- `PRINCIPLES.md`: the principles file, Kyber's nine from the settled decisions plus poteto-mode's 24, one line each.
- `scripts/check_items.py`: `metadata.deprecated` must read `"YYYY-MM-DD: <reason>"`.
- `scripts/check_records.py`: checks a cited `principle` against `PRINCIPLES.md` when the checked folder has one.
- `feedback/README.md`, `usage/README.md`, `README.md`: how the retro reads the records folders and routes changes by owner. `AGENTS.md`: glossary adds Bottleneck report, Owner and Loosening candidate.

## 0.11.0

- skill `kyber-help` v1: added. `/kyber-help` says what to do next from the repo's state and picks the playbook, skill or principle for a situation, handing back one prompt; adapted from pstack's `poteto-help` (`cursor/plugins@69cc683`) and the flow in Matt Pocock's `ask-matt` (`mattpocock/skills@26fa27a`). `scripts/kyber_state.py` (standard library) reads git, dated `docs/worklog/` sessions, `docs/specs/` and any `--docs` folder from a `docs-layout` fill, splits the newest ticket graph into frontier, skipped and blocked tickets, and lists unfinished runs. It reads layers and slots from the run block: `to-spec` and grills follow `docs-layout`, `to-tickets` follows `ticket-batch`, ticket status comes through `ticket-tracker`, and skills a layer adds are routed by their description.

## 0.10.0

The build playbook (phase 8, ADR-0005). One playbook builds a spec's tickets, or a queue of separate changes, on Matt's `implement-spec`, through the base settings and slots only ([ADR-0006](docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

- skill `kyber` v6 → v7: routes a spec's tickets, or a queue of separate PRs, to `build`, which replaces poteto-mode's `autopilot-stack` and `autopilot-full` (they stay disabled).
- playbook `build` v1: added. Requirements, plan the run (spec checkpoint), `divergence-review`, explore, prepare, build the frontier, review and fix, independent verify, open the PRs through `open-pr`'s steps in one pr form, report and clean up.
- extension `base/implement-spec` v1: added. Tickets through `ticket-tracker` and `ticket-batch` (read-only), the graph file where `docs-layout` puts it, PRs against `git.baseBranch` in an `integration`, `stacked` or `independent` shape, drafts only when `pr.draft` is on, browser proof through `ui-proof`. Adds the worker liveness and stale-state guards, local-worktree (cap 1) and cursor-cloud (cap 3) adapters, an independent verify step (gates, one check per criterion, live lane, diff audit; one fix round), and a decision trail next to the ledger.
- skill `divergence-review` v1: added. Built on onestream-developer's `core-adlc-divergence-review`: a fresh-context check of tickets or a plan against the spec, a coverage table, BLOCKER, DECISION and NOTE findings, and a PASS, PASS WITH DECISIONS or RETURN verdict, two rounds at most.
- `AGENTS.md`: glossary adds Build playbook, Divergence review, Decision trail and PR shape.

## 0.9.0

Day-one playbooks with proof (phase 6). Kyber's own playbooks run on vendored playbooks and skills, which stay unedited, and reach team capabilities only through slots ([ADR-0006](docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

- skill `kyber` v5 → v6: routes to Kyber's playbooks in `skills/kyber/playbooks/` before poteto-mode's, falling back to poteto-mode's when one is disabled. Every "run Opening a PR" in any playbook runs `open-pr`. The playbooks reach tickets and UI proof only through the `ticket-tracker` and `ui-proof` slots.
- playbook `fix-bug` v1: added. poteto-mode Bug fix with Matt's `diagnosing-bugs` phases: the ticket through `ticket-tracker`, a feedback loop that goes red on the bug, ranked hypotheses at the design checkpoint, a regression test only when cheap (pstack's skip rule), proof on the same surface on the rebased branch with `ui-proof` for browser changes, and `open-pr`.
- playbook `small-feature` v1: added. poteto-mode Feature at one-PR size: the ticket through `ticket-tracker`, `architect`, seams and one failing acceptance test per criterion through the RED review gate, frozen tests, build, proof with one passing test or live check per criterion, and `open-pr`.
- playbook `review-code` v1: added. Reviews a PR the run didn't write with `code-review`: pins the fixed point and the spec (`ticket-tracker` or a `docs-layout` spec file), runs the repo's checks on the PR head, requires evidence per finding, and stops before posting one `COMMENT` review at every check-in level.
- playbook `open-pr` v1: added. Replaces poteto-mode Opening a PR: `no-comments` instead of `/deslop`, checks re-run on the final branch, body from the resolved `pr` skill (and the repo's validator when one is named), one pr form, a PR against `git.baseBranch` that is a draft when `pr.draft` is on, a pending `ui-proof` run after it opens, and the run record as a PR comment.
- skill `diagnosing-bugs` v1: added. Vendored verbatim from `mattpocock/skills@26fa27a`.
- extension `base/tdd` v1: added. The seams `tdd` confirms with the user are settled at the run's build checkpoint. In `small-feature` and the build playbook only: one failing acceptance test per criterion, a fresh-context RED review against the criteria (two rounds at most), a frozen `test: RED` commit, and proof that frozen tests didn't change.
- extension `base/code-review` v1: added. The fixed point defaults to the merge base with the PR's base (else `git.baseBranch`), the spec comes from the `ticket-tracker` slot or a `docs-layout` spec file, every finding quotes its hunk and names its evidence, and findings are numbered and marked blocking or non-blocking.
- `scripts/check_items.py`: a playbook name is used by one router only, since `disabled.playbooks` and CHANGELOG lines name playbooks without their router.
- `AGENTS.md`: glossary adds RED review gate.

## 0.8.0

One-step install and update. A script clones Kyber into Cursor's local plugin folder (or pulls it), and `/kyber setup` can update Kyber and add a team layer.

- skill `kyber` v4 → v5: `/kyber setup update` (or `/kyber update`) pulls the plugin clone and reports the old and new version, commits and CHANGELOG sections, then asks for a restart. Setup's form gains an optional "add a team layer" question; a named repo (`owner/name`, a clone URL or a folder) is cloned into `~/.kyber/layers/`, its `scripts/link_*.py` run (Kyber-OneStream's `link_onestream_developer.py`, with `--link <checkout>` when it can't find one), and it's appended to `layers` once it loads.
- `skills/kyber/scripts/kyber_install.py`: new. `update` (`git pull --ff-only` in the plugin folder, version and commit before and after) and `add-layer` (clone with `gh repo clone` when gh is signed in, else `git clone` over HTTPS; pull an existing clone; run link scripts; validate; write `layers` through `kyber_config.py setup`, writing nothing when the layer doesn't load). Standard library only.
- `scripts/install.sh`, `scripts/install.ps1`: new. Clone into `~/.cursor/plugins/local/kyber` (`%USERPROFILE%` on Windows) or pull it and print the version change, warn when a pstack plugin is in `~/.cursor/plugins/` (marketplace plugins live in its `cache/`) or say it can't tell, create `~/.kyber/config.json` if missing, and point to a restart and `/kyber setup`. The PowerShell script runs on Windows PowerShell 5.1 and PowerShell 7, writes the config without a BOM, and throws rather than exits so the one-liner can't close the window.
- `README.md`: the install section is rebuilt around the scripts, with an authenticated `gh api` one-liner for the private repo, a clone-first fallback, and a note that `$env:USERPROFILE` expands by itself.
- `tests/test_install.py`: new; runs both install scripts and `kyber_install.py` against local repos. CI checks that `pwsh` is installed so the PowerShell cases run.

## 0.7.0

Layer skills: a layer can declare the skills it brings, so its extensions can gate skills that live in the team's repo rather than in Kyber's base (for example the OneStream layer's `core-design-patterns` and DesignFlow gates over `onestream-developer/.claude/skills/`).

- skill `kyber` v3 → v4: the run block's layer skills load like Kyber's own skills, from the listed path or through their extension.
- `config/layer.schema.json`: new `skills`, a list of paths relative to the layer folder, each a skill folder or a folder of `<name>/SKILL.md` folders.
- `skills/kyber/scripts/kyber_config.py`: layer skills count as base skills for extensions and `disabled.skills`; the first layer to declare a name wins, a skill Kyber ships wins over any layer's (with a warning), and a missing entry warns. The run block gains a `# layer skills` section and `--format json` a `skills` map.

## 0.6.0

Layers and slots: Kyber becomes a generic base ([ADR-0006](docs/adr/0006-generic-base-with-team-and-personal-layers.md), superseding grill decisions 1 and 6). Team and personal content leaves the plugin; it is parked on branch `cursor/onestream-layer-seed-b343` (extensions) and at commit `06ed92b` (seeded feedback), planned for a `kyber/` layer in `datasensesoftware/onestream-developer` and for Ben's `~/.kyber/`.

- skill `kyber` v2 → v3: extensions resolve personal (`~/.kyber/extensions/`), then each team layer in `layers` order, then `extensions/base/`. New **Layers** and **Slots** sections: `ui-proof`, `ticket-tracker`, `ticket-batch`, `docs-layout` and `branch-naming`, each filled by the user, else the first layer, else a generic fallback. Runs branch from `git.baseBranch` (else the repo default) and name branches through the personal router rules or the `branch-naming` slot. PRs are drafts only when `pr.draft` is on. Records go to the run block's `records` folder. Setup asks for team layers and the records folder; the handle is only the feedback author. "Ben" becomes "the user"; the hard limits name an issue tracker, chat, a wiki and email instead of Jira, Teams and Confluence. `worker.md` follows the same settings and slots.
- extension `kyber/pr` removed: team rules (draft-only, OneStream PR template table, AIENG keys, `os-test-ui` question) move to the OneStream layer.
- extension `kyber/domain-modeling` removed: worklog and ADR conventions move to the OneStream layer.
- extension `kyber/grill-with-docs` removed: moves to the OneStream layer.
- extension `kyber/to-spec` removed: moves to the OneStream layer.
- extension `kyber/to-tickets` removed: Jira publishing moves to the OneStream layer.
- extension `bdegrieck/kyber` removed: Ben's branch rule moves to `~/.kyber/extensions/kyber/`.
- `skills/kyber/scripts/kyber_config.py`: `layers` (a layer folder or a repo with `kyber/kyber-layer.json`; first wins; broken or version-mismatched layers are skipped with a warning), layer config overlays under the user's config, slot resolution with layer-relative skill paths, `pr.draft`, `git.baseBranch`, `records`; `TEAM_OWNER` is gone. `setup` takes `--layers` and `--records`.
- `skills/kyber/scripts/kyber_run.py`: records default to `~/.kyber/records/` (or `--records`, or `KYBER_RECORDS`); the plugin clone is never used on its own. Feedback `items` find extension versions through the layered search.
- `config/schema.json`: new `layers`, `records`, `slots`, `pr.draft`, `git.baseBranch`; `handle` is only the feedback author (and `kyber` is no longer refused); `ticket.prompt` is tracker-neutral. `config/defaults.json`: `pr.draft` off. New `config/layer.schema.json` for `kyber-layer.json`, checked in CI.
- `scripts/check_items.py`, `kyber_items.py`: the base plugin accepts only `extensions/base/` and origins `pstack`, `matt` and `kyber`; `onestream-developer` and `personal` are no longer base origins.
- `feedback/`: the 43 seeded entries leave the repo (kept at `06ed92b`); the README documents the format only and drops Ben-specific wording. `usage/README.md` likewise.
- `AGENTS.md`: glossary adds Base, Layer and Slot, and says "the user" instead of Ben. `plugin.json` drops the `onestream` keyword.
- ADR-0006 added; ADR-0001 and ADR-0003 marked amended; grill decisions 1 and 6 marked superseded.

## 0.5.0

Run records and feedback capture (phase 4). Kyber's own router files carry the wiring; no vendored file changes.

- skill `kyber` v1 → v2: every run keeps a run record (step start, end and retries, checkpoint outcomes, skills and extensions used) through `scripts/kyber_run.py`, and `finish` appends a usage line and prints the record as Markdown for the PR. Each checkpoint is recorded as `approved`, `changed`, `rejected` or `passed`; the pr stop asks one "anything to change about how this run went?" question. `/kyber feedback <note>` writes a feedback entry with a category, severity, and the fields the category needs. Agents (router and workers, via `worker.md`) self-report slow steps and bottlenecks on their own judgment, with no fixed time limit, folding repeats into existing entries; self-reports never stop a run.
- `skills/kyber/scripts/kyber_run.py`: `start`, `use`, `step`, `checkpoint`, `finish`, `show`, `feedback`, `update`. Run records live in `~/.kyber/runs/`; usage and feedback go to the plugin clone's `usage/` and `feedback/`, else `~/.kyber/records/`. Standard library only.
- `skills/kyber/scripts/kyber_records.py`: the feedback entry and usage line formats and their validation, shared by the writer and CI.
- `feedback/`: README with the format (fixed categories, catch stage vs earliest possible catch stage, the slow-things shape of cost, measured or suspected cause, fix target and expected savings), seeded with 43 entries converted from Ben's ADLC `SLOW-THINGS.md` (items 1 to 36) and `FEEDBACK.md` (F-001 to F-007).
- `usage/`: README with the monthly append-only table format. No usage lines yet.
- `scripts/check_records.py`: CI checks every feedback entry and usage file, and on pull requests that usage files only grow.
- `scripts/check_versions.py`: a change that touches only `feedback/` and `usage/` needs no plugin bump or CHANGELOG section.
- `AGENTS.md`: glossary adds Run record.

## 0.4.0

The `/kyber` router (phase 3). It runs on `poteto-mode` without editing it: Kyber's rules sit on top and win where they differ.

- skill `kyber` v1: added (router). `/kyber <task>` resolves the config, loads `poteto-mode`, routes past disabled playbooks and skills, tags each step with a checkpoint and stops only where the check-in level says, with one batched form per stop. Evidence before claims goes on every `verify` step. Hard limits hold at every level: no merges, no pushes to the default branch, and a stop before any write outside the repo. Vendored `playbooks/<name>.md` paths map to `playbooks/<name>/PLAYBOOK.md`. The resolved roles stand in for `pstack-models.mdc` and travel into every kickoff with `skills/kyber/worker.md`, and subagents run as `generalPurpose` because Kyber ships no `poteto-agent`. `/kyber setup` detects model slugs, validates the merged config, asks check-in level, budget and handle in one form, and writes only non-default keys to `~/.kyber/config.json`.
- `skills/kyber/scripts/kyber_config.py`: merges `config/defaults.json` with `~/.kyber/config.json`, validates against the schema, applies `models.budget` (to default roles only) and `models.blocked`, checks slugs against the session's models, and resolves extensions personal, then team, then base. Standard library only.
- playbook `babysit` v1 → v2: the `../references/bugbot-triage.md` link becomes `../../references/bugbot-triage.md`, since the playbook moved one folder deeper. Description still accurate.
- extension `kyber/domain-modeling` v1 → v2: `origin: kyber`.
- extension `kyber/grill-with-docs` v1 → v2: `origin: kyber`.
- extension `kyber/pr` v1 → v2: `origin: kyber`.
- extension `kyber/to-spec` v1 → v2: `origin: kyber`.
- extension `kyber/to-tickets` v1 → v2: `origin: kyber`.
- extension `bdegrieck/kyber` v1: added. Branch names: `bdegrieck/{TICKET}_{slug}` locally, `cursor/{TICKET}_{slug}` in the cloud.
- `rules/kyber-start.mdc`: always-applied session-start nudge to start tasks with `/kyber`. `plugin.json` names `skills` and `rules`.
- `config/defaults.json`: `checkins` defaults to `moderate` (decision 4).
- `config/schema.json`: new `handle` key, the person whose `extensions/<handle>/` win over the team's; `kyber` is refused.
- `scripts/check_items.py`, `check_versions.py`, `kyber_items.py`: new `kyber` origin for items written here for the team. `extensions/<owner>/<base>/SKILL.md` are items: `metadata.extends` must name the base skill, team extensions use `origin: kyber` and personal ones `origin: personal`, and changelog lines name them as ``extension `<owner>/<base>` ``. A change to the `kyber` skill counts as a router change.

## 0.3.0

Matt Pocock's skills, vendored verbatim from `mattpocock/skills@26fa27ad68141638ee4bc87a99b37dbca79a13da`. Only the frontmatter `metadata` gains kyber's provenance keys; every other file is byte-identical to upstream.

- skill `codebase-design` v1: added.
- skill `code-review` v1: added.
- skill `domain-modeling` v1: added.
- skill `grilling` v1: added.
- skill `grill-with-docs` v1: added.
- skill `implement` v1: added.
- skill `implement-spec` v1: added.
- skill `improve-codebase-architecture` v1: added.
- skill `pr` v1: added.
- skill `tdd` v1: added. Matt's `tdd` takes the name; pstack's `tdd` is not shipped.
- skill `to-spec` v1: added.
- skill `to-tickets` v1: added.
- Team extension skills under `extensions/kyber/<base-skill>/SKILL.md`, each naming its base skill, using it unchanged and adding rules that take precedence: `pr` (draft PRs, the repo's PR template as the body, the offline PR validator in `scripts/`, the `os-test-ui` question for UI PRs), `domain-modeling` (glossary location, worklog, ADR format and index, linking rules), `grill-with-docs` (grill recorded in a worklog session, then promoted through the `domain-modeling` extension), `to-spec` (spec in the session's `docs/worklog/.../designs/`), `to-tickets` (publish to Jira through the `jira-batch-publish` add-on).
- `scripts/check_items.py`: only kyber's own metadata keys must be strings, so upstream metadata such as `pr`'s nested `credits` map stays as written.

## 0.2.0

- Vendor pstack verbatim from `cursor/plugins@69cc683`: the `poteto-mode` router with all 22 playbooks, and the skills the playbooks and router use. Text is unchanged apart from the added frontmatter `metadata` (and `name`/`description` on playbooks, which have none upstream). Upstream flat `playbooks/<name>.md` files move to `playbooks/<name>/PLAYBOOK.md`.
- `scripts/check_versions.py`: a playbook whose body changed but whose `description` did not needs `description still accurate` in its CHANGELOG line. Changes that move `upstream-commit` (upstream re-syncs) are exempt.
- `config/defaults.json`: `disabled.playbooks` lists `autopilot-stack` and `autopilot-full`; `disabled.skills` lists `typescript-best-practices`.
- Not vendored: pstack `tdd` (Kyber ships Matt Pocock's `tdd`), `setup-pstack` and the verification-skill generators it offers (Kyber's `config/defaults.json` holds the model roles), and the `poteto-agent` subagent definition.
- skill `poteto-mode` v1: added (router).
- playbook `authoring-a-skill` v1: added.
- playbook `autonomous-run` v1: added.
- playbook `autopilot-full` v1: added.
- playbook `autopilot-stack` v1: added.
- playbook `babysit` v1: added.
- playbook `bug-fix` v1: added.
- playbook `eval` v1: added.
- playbook `feature` v1: added.
- playbook `hillclimb` v1: added.
- playbook `investigation` v1: added.
- playbook `multi-phase-plan` v1: added.
- playbook `opening-a-pr` v1: added.
- playbook `pause-safely` v1: added.
- playbook `perf-issue` v1: added.
- playbook `prototype` v1: added.
- playbook `refactoring` v1: added.
- playbook `runtime-forensics` v1: added.
- playbook `session-pickup` v1: added.
- playbook `shipping` v1: added.
- playbook `trace-forensics` v1: added.
- playbook `visual-parity` v1: added.
- playbook `worktree-cleanup` v1: added.
- skill `architect` v1: added.
- skill `arena` v1: added.
- skill `benchmark-checklist` v1: added.
- skill `bro` v1: added.
- skill `figure-it-out` v1: added.
- skill `in-your-own-words` v1: added.
- skill `interrogate` v1: added.
- skill `ketchup` v1: added.
- skill `no-comments` v1: added.
- skill `principle-attack-the-premise` v1: added.
- skill `principle-boundary-discipline` v1: added.
- skill `principle-build-the-lever` v1: added.
- skill `principle-encode-lessons-in-structure` v1: added.
- skill `principle-exhaust-the-design-space` v1: added.
- skill `principle-experience-first` v1: added.
- skill `principle-explain-the-number` v1: added.
- skill `principle-fix-root-causes` v1: added.
- skill `principle-foundational-thinking` v1: added.
- skill `principle-guard-the-context-window` v1: added.
- skill `principle-laziness-protocol` v1: added.
- skill `principle-make-operations-idempotent` v1: added.
- skill `principle-migrate-callers-then-delete-legacy-apis` v1: added.
- skill `principle-minimize-reader-load` v1: added.
- skill `principle-model-the-domain` v1: added.
- skill `principle-never-block-on-the-human` v1: added.
- skill `principle-outcome-oriented-execution` v1: added.
- skill `principle-prove-it-works` v1: added.
- skill `principle-redesign-from-first-principles` v1: added.
- skill `principle-separate-before-serializing-shared-state` v1: added.
- skill `principle-sequence-verifiable-units` v1: added.
- skill `principle-subtract-before-you-add` v1: added.
- skill `principle-test-behavior-not-implementation` v1: added.
- skill `principle-type-system-discipline` v1: added.
- skill `show-me-your-work` v1: added.
- skill `swarm` v1: added.
- skill `technical-writing` v1: added.
- skill `typescript-best-practices` v1: added.
- skill `unslop` v1: added.
- skill `why` v1: added.

## 0.1.2

- Design docs: the phase-plan grill worklog (`docs/worklog/2026-12-11-kyber-phase-plan/`), ADR-0001 to ADR-0005 (Proposed) in `docs/adr/`, and the domain glossary in `AGENTS.md`. No skills or playbooks yet.

## 0.1.1

- CI gates: `scripts/check_items.py` (origin metadata on every skill and playbook), `scripts/check_versions.py` (item `kyber-version` bump, plugin SemVer level and CHANGELOG section against the PR base), `scripts/check_playbooks.py` (no human branching, known checkpoint tags), with fixture tests in `tests/`. No skills or playbooks yet.

## 0.1.0

- Scaffold: plugin manifest, `config/defaults.json` and `config/schema.json` (schemaVersion 1), MIT notices for pstack and Matt Pocock's skills, CI that validates the manifest and the defaults. No skills or playbooks yet.
