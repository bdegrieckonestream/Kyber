---
name: xpf-cloud-pull
description: "Pointer to xperiflow's own xpf-cloud-pull skill, which copies a cloud Xperiflow environment (framework DB, DataSources DB, chosen project DBs and their storage containers) to local SQL Server and storage with python -m environment.cloud_sync.pull_from_cloud. Use when someone wants a cloud project on their machine (pull an env or project down, import bacpacs from cloud, reproduce a cloud project locally, os-bug-repro's project tier), wants to check or set up its prerequisites, or hits its errors (sqlpackage NullReferenceException, azcopy 403 or 401, HYT00 after an import, .env.cloud.<env> missing keys). It checks the machine first, writes .env.cloud.<env> with every CLOUD_* value for the environment the ticket names, discovered admin-free from OneStream's naming conventions confirmed by DNS, with the SQL login from a Cursor secret pair or Key Vault, refusing anything not shown to be QA (and deletes it after), then follows the skill in the xperiflow checkout."
metadata:
  kyber-version: "6"
  origin: kyber
---

# Pull a cloud Xperiflow environment (pointer)

The pull is code in the xperiflow repo (`environment/cloud_sync/`, a click CLI), and so is its skill: `.claude/skills/xpf-cloud-pull/SKILL.md` in `DataSenseSoftware/xperiflow`. Its version check, firewall steps, resume flags and pitfalls all name files in that checkout, so Kyber ships this pointer instead of a copy that would drift from the code it drives. The setup source is the Confluence how-to, "(XPF) How-to: Use xpf-cloud-pull skill": <https://datasensesoftware.atlassian.net/wiki/spaces/AIENG/pages/2908880901/XPF+How-to+Use+xpf-cloud-pull+skill>.

## Steps

1. **Find the xperiflow checkout.** The workspace repo when it is xperiflow (its root holds `environment/cloud_sync/`), else a checkout beside it, else ask the user for the path. On a Cloud Agent VM, look under `/agent/repos/`. Don't clone it to run a pull; the pull needs that checkout's `.env` files and conda env.
2. **Check it has the pull.** `git -C <xperiflow> ls-tree -d HEAD environment/cloud_sync` lists it. If not, stop and say the checked-out branch has no cloud pull.
3. **Preflight.** Run this skill's read-only check, with the environment the pull will use:

   ```powershell
   & <this skill>\scripts\check_cloud_pull.ps1 -Xperiflow <xperiflow> -SourceEnv <env>
   ```

   It prints one line per prerequisite from the how-to: Windows, the checkout and its framework version, `sqlpackage` 170.3.93.6 or later in `bin\`, `az`, `azcopy`, `sqlcmd`, `.env`'s `FRAMEWORK_DATABASE_RESOURCE`, `az login` (or the service principal, only when the SQL login still needs a vault), the environment (the QA gate, then each `CLOUD_*` key and where it came from: the machine's environment, [`environments.json`](environments.json), the naming convention confirmed by DNS, an optional Azure override, or Key Vault), read access to the SQL login's secrets (`already has read access`, or a 403 naming the admin-free fix and the role or policy), the nine keys of `.env.cloud.<env>` (with `CLOUD_SITE_NAME`'s case and the `sgds<env><instance>` storage name), free disk, the resource group and storage-copy rights (a WARN, not a fail, with the admin-free option when they can't be confirmed), the public IP, and the local SQL Server. It never prints a value. `-Offline` skips Azure, network and SQL for a first look. Add `-HumanLogin` to read a vault with your own `az login` instead of the service principal.
   - **FAIL:** give the user the fix the line names, with the how-to section it cites, and the page link. Do a fix yourself only when it is local and needs no secret or permission (installing a tool with the user's OK). Never ask for a password in chat. Discovery needs no Azure role; the SQL login's admin-free fix is a Cursor secret pair or `-HumanLogin` ([README.md](README.md#sql-login)). A vault grant is optional and goes to an admin with the `az` command the line prints ([README.md](README.md#azure-roles-optional)); never grant access yourself.
   - **ASK:** put each in front of the user and wait: the firewall rule for this IP, that each project ID has a `FOR_<id>` database, and that local work is saved (the pull replaces the local framework and datasources DBs and mixes cloud blobs into local containers, which are not backed up).
   - Run it again until it prints no `FAIL`, then go on.
4. **Write `.env.cloud.<env>`** when the preflight said it will (no file yet, shown to be QA, every key has a source):

   ```powershell
   & <this skill>\scripts\cloud_pull_secrets.ps1 write -Xperiflow <xperiflow> -SourceEnv <env>
   ```

   Pass the environment name from the ticket (`<env>-ais<N>`, for example `aisqa2-ais2` or `aistage-ais1`); it needs no entry in the map. The seven non-secret keys are discovered admin-free: the machine's environment first (a Cursor environment secret, to override anything), then a value pinned in `environments.json`, then OneStream's naming conventions (SQL server `sql-ds-<env>-<instance>`, resource group `rg-ds-<env>-<INSTANCE>`, databases, storage `sgds<env><instance>`, site `<env>.onestreamtest.com-<INSTANCE>`), confirmed live by DNS and needing no Azure role; the subscription is the one the principal can see. A Reader role, when the principal has one, only corrects a renamed resource. The SQL login comes from a Cursor `CLOUD_SQL_USER`/`CLOUD_SQL_PASSWORD` pair, else Key Vault (the map's vault hint, then `kv-cs-<env>-<instance>`, then `kv<env>`), else your own login with `-HumanLogin`. It signs in only when a key still needs Azure (the service principal from `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` and `AZURE_TENANT_ID` when all three are set, else the existing `az login`) and only reads. It prints key names and their source only. On `FAIL` (not QA, undeployed, a key with no source, variables for another environment, no SQL login) stop and tell the user the line and its admin-free fix. After the pull, success or not, run it with `remove`: it deletes the file it wrote and signs the service principal out. It never touches a `.env.cloud.<env>` it didn't write. How the SQL login, the pull's own Azure steps, vaults, roles and audit logs work: [README.md](README.md).
5. **Read and follow `<xperiflow>/.claude/skills/xpf-cloud-pull/SKILL.md` in full**, from that checkout, with commands run at its root. When the session already lists xperiflow's own `xpf-cloud-pull` skill, use it; this pointer adds only the preflight and the secrets file. Every rule there applies, including the version check that must print `MATCH` before a pull, and never printing `.env.cloud.<env>`. Don't run the pull with `-v` unless debugging a failure: its log holds the storage account key and SAS tokens, so treat it as a secret and delete it after.
6. **If that file is missing,** say so and point the user to the how-to above. Don't reconstruct the steps from memory. When a step fails, check the how-to's Pitfalls and `<xperiflow>/docs/worklog/2026-10-22-restore-db-skill/pitfalls.md` before diagnosing from scratch.

## Kyber's limits on top

These come from Kyber's [`os-bug-repro`](../os-bug-repro/SKILL.md), which runs the pull for its project tier:

- **QA environments only.** Pull from a QA or QA-internal environment. The scripts refuse an `environments.json` entry with any kind but `qa`, a `prd<N>` instance, a name that looks like production or a customer, and an environment whose `SiteName` tag in Azure is on a non-internal domain (such as the customer `onestreamcloud.com`). An environment with no entry is pulled only when `<env>.onestreamtest.com` resolves by DNS (or a `SiteName` tag shows it is internal). If the environment is a customer one, or you can't tell, stop and ask. <!-- pragma: allowlist secret -->
- **Firewall: ask first, remove after.** The pull's `[preflight]` step adds the rules without asking. Tell the user the public IP and server first (the check prints them) and ask before running it. If Azure refuses, show the redacted error and the missing permission; never grant yourself access. If a run stops before `teardown`, say the rule may still be there.
- **Windows only today.** The pull uses `sqlpackage.exe`, Windows authentication and Windows services. On a Linux Cloud Agent VM, stop, say `project tier not available on Linux yet`, and don't patch the pull from inside another task.
