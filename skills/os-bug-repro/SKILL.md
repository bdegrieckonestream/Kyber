---
name: os-bug-repro
description: "Draft. Bring up a OneStream backend a bug can be reproduced on, on a laptop or a Cursor Cloud Agent VM, and capture the before and after screenshots of a Synapse UI bug with os-test-ui's harness. Real data first, with no prompt needed beyond the ticket: by default the reporter's project pulled from the ticket's QA environment via xpf-cloud-pull onto the Docker Xperiflow stack (a Linux cloud VM sets itself up); when the pull can't run here, a local Synapse pointed at the environment's live backend (synapse-live-env, a person signs in once); else that stack with a sim, and Synapse's hermetic fake XperiFlow only as a last resort. Reads run variables such as SITE_NAME from the prompt or the environment. Use when fix-bug or diagnosing-bugs needs a feedback loop for a Synapse or Xperiflow bug, or when asked to reproduce a QA ticket on its project and environment."
metadata:
  kyber-version: "12"
  origin: kyber
---

# Reproduce a OneStream bug (os-bug-repro)

This skill sets up the surface for `diagnosing-bugs` Phases 1 and 2. It runs nothing new: each tier points at the skill or script that already brings it up. The loop itself (a Playwright spec that goes red on the bug) is still `diagnosing-bugs` loop 4.

## 1. Inputs

The ticket QA filed carries the project and the AI environment the bug was found in. Read it through the run block's `ticket-tracker` slot. The task text (the Teams message that started the run) fills a value the ticket leaves out; when both give one and they differ, ask.

| Input | Where it comes from | Missing |
| --- | --- | --- |
| Jira key | Task text | Stop: fix-bug needs it |
| Project | The ticket: a project name or ID, as QA saw it | Ask the user in `questions.md`; only the sim and fake tiers can run meanwhile |
| Environment | The ticket: the site and AI instance, such as `aistage.onestreamtest.com (AIS: ais1)`, matched to a key in [`synapse-live-env`'s map](../synapse-live-env/live-environments.json) (`aistage-ais1`) or `xpf-cloud-pull`'s | Same as project |
| Screen and steps | The ticket's repro steps | Draft them from the ticket and mark them drafted |

Write the four values and their sources at the top of the run's notes. Never guess a project or an environment.

**Several tickets (a fix-bug batch).** Read the four values for every ticket first. fix-bug's `kyber_tickets.py group` gives one group per AI environment with the union of its tickets' projects, and each group is one pull: `cloud_pull.ps1 -SourceEnv <environment> -Projects <every project in the group>`, with IDs or names as the tickets give them (names resolve in the cloud framework's `Project` table). The pull brings every project into one stack and one engine check lists them all. A project the stack already holds from that environment isn't imported again, so a rerun, or a ticket added later, imports only what's new. The stack holds one environment: the next environment's pull replaces it, so finish reproducing, fixing and verifying a group's tickets before pulling the next group. Each ticket's screenshots go in its own folder (`<run folder>/<jira key>/`).

**Run variables.** fix-bug step 1's `kyber_vars.py` call names these, so the report says where each came from; a value in the prompt wins over the environment's:

| Variable | Used by | When not set |
| --- | --- | --- |
| `SITE_NAME` | The Linux bootstrap's `container.env` (it only keys the local Azurite containers) | `container.env.example`'s template with this machine's user plus `-cloud` |
| `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID` | The pull's discovery, Key Vault and storage SAS reads | The existing `az login`; with neither, the preflight's FAIL names the fix |
| `CLOUD_SQL_USER`, `CLOUD_SQL_PASSWORD` | The cloud SQL login | Key Vault through the service principal |
| `UV_PUBLISH_TOKEN`, `AZURE_DEV_OPS_PAT`, `XPF_PACKAGE_PAT` | The `.venv`, the image build and Synapse's `.npmrc` (first one set) | The bootstrap's FAIL names all three |
| `OS_TEST_UI_SYNAPSE` | The Synapse checkout os-test-ui uses | `scripts/synapse_path.ps1`'s lookup |

Load the run's variables file (fix-bug step 1) in every shell that runs a script below.

**QA environments only.** Point Synapse at, or pull from, only a QA or QA-internal environment (`kind: qa` in the maps). Those hold no customer data. If the environment named is a customer environment, or you can't tell, stop and ask; never touch customer data.

## 2. Pick the tier: real data first

Reproduce on the reporter's real project whenever you can. Real data and a real engine answer are the evidence a reviewer trusts; a fake backend only shows what someone thought the engine would say. The project tier is the default: it needs no person to sign in, so a run started from Teams with only a ticket link reaches it, and it can verify a fix on either side. Move down a tier only when the one above can't run here or can't go red, and say why.

| Tier | Backend | Use it for |
| --- | --- | --- |
| **Project** | The Docker Xperiflow stack plus the reporter's project, pulled from the AI environment | The default for every Synapse or Xperiflow bug whose ticket names a QA project and environment |
| **Live environment** | A local Synapse pointed at the environment's deployed XperiFlow and OIS ([`synapse-live-env`](../synapse-live-env/SKILL.md)); a person signs in once | A Synapse or frontend bug when the pull can't run here (a 40615 from this VM's egress, no SQL login, a DB not named `FOR_<id>`) and the environment is in `synapse-live-env`'s map |
| **Sim** | The Docker Xperiflow stack with a sim (`pennyblack_fast`) | Bugs that need a real engine answer but no particular project, or when the project tier can't run on this machine |
| **Fake** | Synapse's `e2e/fake-xperiflow` (hermetic, MSW handlers, port 4010) | Last resort, for a Synapse display bug neither real tier can put on screen. Every screenshot from it is labelled `fake backend`, and the reply says why the real tiers couldn't reproduce it |

**Skip the pull only when the ticket clearly can't use it:** the bug touches no engine data (a build, lint, packaging or docs bug), or the ticket names no project or environment and the user hasn't answered yet (the Missing column above). A slow or failing pull is not a skip: report its failing line and move down a tier. The report's Skipped line says which case applied.

## 3. Bring the tier up

**Docker stack (project and sim tiers).** Follow xperiflow's `xpf-cloud-agent-setup` skill (`.claude/skills/xpf-cloud-agent-setup/SKILL.md` in the xperiflow repo) for Docker SQL, the image and the caller. It writes `container.env` from the Cloud Agent's secrets. Then start Synapse with the `os-test-ui` skill's script on Linux (`skills/os-test-ui/scripts/stack.sh up <name> <synapse worktree> <port> <run dir>`, backend `http://127.0.0.1:11177`) or `stack.ps1` on Windows. [synapse-stack.md](../os-test-ui/references/synapse-stack.md) covers what the cloud VM injects and why the script clears it.

**Live environment tier.** Follow [`synapse-live-env`](../synapse-live-env/SKILL.md): `check`, `setup`, `start`, then `sign-in`. On a cloud VM, give the user the agent's desktop link and wait for them to sign in once, unless a native test account is in the Cursor secrets. Run `discover` when the entry has no appUniqueId. The red spec loads the saved `storage-state.json` and clears the `synapse-application` cookie before it navigates. Its rules apply on top of these:

- **No destructive actions on the live environment.** Read and navigate. Don't delete, retrain, publish or overwrite anything there. A repro that has to write asks the user first and uses a project made for the run (`kyber-repro-<jira key>`).
- **Backend fixes can't be verified here.** The backend is the environment's deployed engine. When the fix lands in xperiflow, reproduce here, then verify the fix on the project or sim tier and say so.
- **Fall back** to the sim tier when the environment has no map entry, OIS sign-in can't happen (no person and no test account), or the OIS client secret has no source: no `OIS_CLIENT_SECRET_<KEY>` Cursor secret and no readable `kvaisqa2` copy (`check` names which); say which.
- **Azure access for cloud agents** (Cursor egress blocks, the `kvaisqa2` copies, what still needs an admin): [xpf-cloud-pull's runbook](../xpf-cloud-pull/references/azure-access-setup.md). The checks print the VM's egress IP and flag one outside the allowlisted blocks.

**Project tier.** On a Linux Cloud Agent VM, `cloud_pull.ps1` sets the machine up itself before the pull (`linux_bootstrap.py prepare`: tools, Docker, `container.env`, the `.venv`, SQL Server 2025 and Azurite) and ends with the engine running on the pulled project (`engine`), so no `xpf-cloud-agent-setup` pass is needed first. Run Kyber's [`xpf-cloud-pull`](../xpf-cloud-pull/SKILL.md) with `--source-env <AI environment>` and the ticket's project (every project of a batch group at once). Its step 3 preflight (`scripts/check_cloud_pull.ps1`) checks every prerequisite in the Confluence how-to and gives the fix for each gap; bring its `FAIL` and `ASK` lines to the user, with the how-to link, before the pull. On a Cloud Agent VM the `ASK` lines don't stop the run: the firewall line is already OK there, the VM's local DBs and containers hold no work to save, and Kyber's import refuses a project DB not named `FOR_<id>`. Note each in the run's notes. Then it follows xperiflow's own skill, every check in its "Version check" and "Before the pull" sections included, and runs the pull with one command, `xpf-cloud-pull`'s `scripts/cloud_pull.ps1 -Xperiflow <checkout> -SourceEnv <AI environment> -Projects <id or name>[,<id or name>]`. When the environment's storage SAS resolves, that command copies the project's blobs with it, so no storage role, network rule or key listing is needed. Otherwise the pull copies storage itself.

- **Config files, discovered admin-free.** Take the AI environment from the ticket, exactly as written (for example `aisqa2-ais2`). `xpf-cloud-pull` step 4 (`cloud_pull_secrets.ps1 write`) discovers its seven non-secret `CLOUD_*` values from OneStream's naming conventions confirmed by DNS (no Azure role needed), and its SQL login from a Cursor secret pair, else Key Vault (signed in as the service principal `AZURE_CLIENT_ID`/`AZURE_CLIENT_SECRET`/`AZURE_TENANT_ID`, or the developer's own `az login` with `-HumanLogin`), writes `.env.cloud.<env>`, and `remove` deletes it after the pull. An environment it can't show is QA, or that isn't deployed, stops the tier: ask the user. A denial names the admin-free fix (a Cursor `CLOUD_SQL_USER`/`CLOUD_SQL_PASSWORD` pair, or `-HumanLogin`) and any optional grant. `.env`'s `FRAMEWORK_DATABASE_RESOURCE` (the local SQL Server: Windows authentication on Windows, `SQL_USER` over SQL authentication on Linux) is the machine's own. Never print either file.
- **Firewall: never on a cloud agent.** On a Cursor cloud VM Kyber adds no SQL firewall or storage network rule, and `cloud_pull.ps1` stops before any pull that would. A 40615 means this VM's egress is outside the allowlisted blocks (a restricted-egress environment): write that in the run's notes with the IP the message names, and use the live environment tier or the sim tier. Never add a rule.
- **Firewall elsewhere: ask first, remove after.** On a person's machine the pull's `preflight` step adds a temporary firewall rule (`dev-pull-<user>`) for this machine's public IP on the cloud SQL server and its storage account, and `teardown` removes it. Before the pull, tell the user the IP and the server and ask to add it. When Azure refuses (no rights on that environment, a 403 on storage, `az` not signed in), stop and show the user the redacted error and which permission is missing; never grant yourself access. If a run stops before `teardown`, say the rule may still be there and offer to remove it.
- **Linux: SQL Server 2025 in Docker.** On a Linux VM `cloud_pull.ps1` imports the bacpacs itself over SQL authentication with the Linux `sqlpackage`, then runs xperiflow's pull with `--skip-import` (xpf-cloud-pull's "Linux" limit). It needs xperiflow's Docker `sql-server` service (SQL Server 2025), `.env`'s `SQL_USER` as a sysadmin (`sa`), and project DBs named `FOR_<id>` on the cloud. When it can't run (the cloud refuses this IP, or a DB isn't `FOR_<id>`), write why in the run's notes and the report and use the live environment tier for a Synapse or frontend bug whose environment is in its map, else the sim tier. Don't patch the pull from inside a bug run.

**Sim tier.** Run the sim from `xpf-cloud-agent-setup` Phase 6, then seed whatever state the ticket needs on the engine, as os-test-ui step 4 describes ([procedure.md](../os-test-ui/references/procedure.md)) (readable labels such as `North Region`, `Store 0042`).

**Fake tier.** Follow the Synapse repo's `e2e/README.md` ("Hermetic suite"). Add a scenario in `e2e/fake-xperiflow/scenarios.ts` that returns the state the ticket describes, with readable labels. The red spec goes in `e2e/hermetic/<screen>.spec.ts`.

## 4. Screenshots

- **Playwright preflight first.** Before the red spec runs, run `bash ../kyber/scripts/ensure_playwright.sh --dir <synapse worktree>` (relative to this skill; `ensure_playwright.ps1 -Dir <worktree>` on Windows). It uses the worktree's pinned `@playwright/test` (from its lockfile) and installs it, or Chromium, when missing, in a cache outside the repo. On `Not ready`, stop and tell the user its `FAIL` line and reason (no network, no sudo); a bug with no screenshots is not reproduced.
- **os-test-ui's harness.** Synapse runs from os-test-ui's `stack.sh up` (or `stack.ps1`) against the tier's backend, and the red spec runs in os-test-ui's Playwright harness (`scripts/harness`), so the before and after images come from one spec, viewport and set of settled-UI rules. Its `check_setup.ps1` FAIL lines are blockers to report, never to work around.
- **Before.** When the red spec fails on the bug, capture the screen showing it with the harness's settled-UI rules ([specs.md](../os-test-ui/references/specs.md); open menus fully visible, no animation running). Name it `before-<jira key>-<what>.png`.
- **After.** fix-bug step 6 reruns the same spec on the fixed branch; capture the same screen as `after-<jira key>-<what>.png`.
- **After the PR opens,** os-test-ui verifies it as the run's `ui-proof` when the run block leaves that slot to the base fallback (a run started from Teams carries no config): its claims are the ticket's acceptance criteria, run on the same tier and project, read-only unless the user approved a write. A fill the run block names wins.
- **No screen, no screenshots.** A bug with no Synapse or Websmith screen (an engine API answer, a job, a script) skips the screenshots and os-test-ui: its loop is the failing request or test, and the report's Skipped line says `no UI surface`.
- View every image before it goes anywhere, and write one plain sentence per image saying what it shows and which tier produced it (`live environment <key>` for the live tier). On the live tier, `after` runs the fixed Synapse against the same environment.
- Posting is Kyber `open-pr` step 5, which embeds the before and after images inline from GitHub and never as a Cursor link: `gh pr comment --attach` when `kyber_pr_media.py mode` says `attach`, else `kyber_pr_media.py publish` to the repo's `kyber-media` branch and its Markdown in the body or a comment, then `kyber_pr_media.py check`. A cloud worker whose `gh` is read-only publishes the images itself; it no longer hands them to the coordinator.

## 5. Clean up

Stop only what this run started (`stack.sh down`, the fake's process, the caller tmux session; on the live tier, the Synapse tmux session and `live_env restore`, which deletes the saved session). Leave the Docker stack up when the run might continue; say so in the reply. Never print `container.env`, `.env.cloud.*`, `.env.local`, `storage-state.json` or a `-v` pull log.
