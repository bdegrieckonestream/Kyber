---
name: xpf-cloud-pull
description: "Pointer to xperiflow's own xpf-cloud-pull skill, which copies a cloud Xperiflow environment (framework DB, DataSources DB, chosen project DBs and their storage containers) to local SQL Server and storage with python -m environment.cloud_sync.pull_from_cloud. Use when someone wants a cloud project on their machine (pull an env or project down, import bacpacs from cloud, reproduce a cloud project locally, os-bug-repro's project tier), wants to check or set up its prerequisites, or hits its errors (sqlpackage NullReferenceException, azcopy 403 or 401, HYT00 after an import, .env.cloud.<env> missing keys). It checks the machine first, then finds the xperiflow checkout and follows the skill there."
metadata:
  kyber-version: "2"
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

   It prints one line per prerequisite from the how-to: Windows, the checkout and its framework version, `sqlpackage` 170.3.93.6 or later in `bin\`, `az`, `azcopy`, `sqlcmd`, `.env`'s `FRAMEWORK_DATABASE_RESOURCE`, the nine `CLOUD_*` keys of `.env.cloud.<env>` (with `CLOUD_SITE_NAME`'s case and the `sgds<env><instance>` storage name), free disk, `az login`, key vault `kvaisqa2` for an `aisqa2-*` environment, the resource group, storage key or Storage Blob Data Reader access, the public IP, and the local SQL Server. It never prints a value. `-Offline` skips Azure, network and SQL for a first look.
   - **FAIL:** give the user the fix the line names, with the how-to section it cites, and the page link. Do a fix yourself only when it is local and needs no secret or permission (installing a tool with the user's OK, copying the `.env.cloud.<env>` template with its non-secret values). The SQL user and password stay with the user: they copy them from the key vault into the file; never ask for them in chat. A missing Azure role or key vault access goes to the environment owner; never grant it yourself.
   - **ASK:** put each in front of the user and wait: where a non-`aisqa2` environment's SQL login lives, the firewall rule for this IP, that each project ID has a `FOR_<id>` database, and that local work is saved (the pull replaces the local framework and datasources DBs and mixes cloud blobs into local containers, which are not backed up).
   - Run it again until it prints no `FAIL`, then go on.
4. **Read and follow `<xperiflow>/.claude/skills/xpf-cloud-pull/SKILL.md` in full**, from that checkout, with commands run at its root. When the session already lists xperiflow's own `xpf-cloud-pull` skill, use it; this pointer adds only the preflight. Every rule there applies, including the version check that must print `MATCH` before a pull, and never printing `.env.cloud.<env>`. Don't run the pull with `-v` unless debugging a failure: its log holds the storage account key and SAS tokens, so treat it as a secret and delete it after.
5. **If that file is missing,** say so and point the user to the how-to above. Don't reconstruct the steps from memory. When a step fails, check the how-to's Pitfalls and `<xperiflow>/docs/worklog/2026-10-22-restore-db-skill/pitfalls.md` before diagnosing from scratch.

## Kyber's limits on top

These come from Kyber's [`os-bug-repro`](../os-bug-repro/SKILL.md), which runs the pull for its project tier:

- **QA environments only.** Pull from a QA or QA-internal environment. If the environment is a customer one, or you can't tell, stop and ask.
- **Firewall: ask first, remove after.** The pull's `[preflight]` step adds the rules without asking. Tell the user the public IP and server first (the check prints them) and ask before running it. If Azure refuses, show the redacted error and the missing permission; never grant yourself access. If a run stops before `teardown`, say the rule may still be there.
- **Windows only today.** The pull uses `sqlpackage.exe`, Windows authentication and Windows services. On a Linux Cloud Agent VM, stop, say `project tier not available on Linux yet`, and don't patch the pull from inside another task.
