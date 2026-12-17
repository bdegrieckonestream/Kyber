---
name: xpf-cloud-pull
description: "Pointer to xperiflow's own xpf-cloud-pull skill, which copies a cloud Xperiflow environment (framework DB, DataSources DB, chosen project DBs and their storage containers) to local SQL Server and storage with python -m environment.cloud_sync.pull_from_cloud. Use when someone wants a cloud project on their machine (pull an env or project down, import bacpacs from cloud, reproduce a cloud project locally, os-bug-repro's project tier) or hits its errors (sqlpackage NullReferenceException, azcopy 403 or 401, HYT00 after an import, .env.cloud.<env> missing keys). It finds the xperiflow checkout and follows the skill there."
metadata:
  kyber-version: "1"
  origin: kyber
---

# Pull a cloud Xperiflow environment (pointer)

The pull is code in the xperiflow repo (`environment/cloud_sync/`, a click CLI), and so is its skill: `.claude/skills/xpf-cloud-pull/SKILL.md` in `DataSenseSoftware/xperiflow`. Its version check, firewall steps, resume flags and pitfalls all name files in that checkout, so Kyber ships this pointer instead of a copy that would drift from the code it drives.

## Steps

1. **Find the xperiflow checkout.** The workspace repo when it is xperiflow (its root holds `environment/cloud_sync/`), else a checkout beside it, else ask the user for the path. On a Cloud Agent VM, look under `/agent/repos/`. Don't clone it to run a pull; the pull needs that checkout's `.env` files and conda env.
2. **Check it has the pull.** `git -C <xperiflow> ls-tree -d HEAD environment/cloud_sync` lists it. If not, stop and say the checked-out branch has no cloud pull.
3. **Read and follow `<xperiflow>/.claude/skills/xpf-cloud-pull/SKILL.md` in full**, from that checkout, with commands run at its root. When the session already lists xperiflow's own `xpf-cloud-pull` skill, use it; this pointer adds nothing to it. Every rule there applies, including the version check that must print `MATCH` before a pull, and never printing `.env.cloud.<env>`.
4. **If that file is missing,** say so and point the user to the Confluence how-to, "(XPF) How-to: Use xpf-cloud-pull skill": <https://datasensesoftware.atlassian.net/wiki/spaces/AIENG/pages/2908880901/XPF+How-to+Use+xpf-cloud-pull+skill>. Don't reconstruct the steps from memory.

## Kyber's limits on top

These come from Kyber's [`os-bug-repro`](../os-bug-repro/SKILL.md), which runs the pull for its project tier:

- **QA environments only.** Pull from a QA or QA-internal environment. If the environment is a customer one, or you can't tell, stop and ask.
- **Firewall: ask first, remove after.** Tell the user the public IP and server the `preflight` step will allow, and ask before running it. If Azure refuses, show the redacted error and the missing permission; never grant yourself access. If a run stops before `teardown`, say the rule may still be there.
- **Windows only today.** The pull uses `sqlpackage.exe`, Windows authentication and Windows services. On a Linux Cloud Agent VM, stop, say `project tier not available on Linux yet`, and don't patch the pull from inside another task.
