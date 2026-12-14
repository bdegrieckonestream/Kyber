---
title: "npm ci in a new worktree is the biggest bottleneck"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: pr-verification
cost: "6 min (incomplete), then 19 min with 72 corrupted-tarball retries"
cause: suspected
fix-target: "synapse install: pnpm shared store or a Dev Drive npm cache"
savings: "Up to 20 min per new worktree (from the ranked summary)"
related:
  - "2026-10-28-npm-ci-failed-3-times-with-enotempty.md"
source: "adlc/SLOW-THINGS.md item 3"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 3, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.**

- First `npm ci` plus `npm run lint` took 350 s and ended with `'oxlint' is not recognized`. Afterwards `node_modules/oxlint` existed but `node_modules/.bin` did not exist at all, so the install did not finish cleanly. The output was piped through `Select-Object -Last 8`, which hid the real error.
- Second `npm ci` (logging to `npm-ci.log`) had been running for more than 20 minutes with no output when this entry was written.
- Every new worktree needs its own `node_modules` (about 625 top-level packages in synapse), so each worktree pays this cost again.

**Update, same day: the second `npm ci` finished.** It took 19 minutes for 917 packages and exited 0. `npm-ci.log` has 72 lines matching `corrupted`, all of the form `npm warn tarball tarball data for <pkg> seems to be corrupted. Trying again.` (for example `nanoid`, `marked`). So npm was downloading or reading many tarballs, failing the integrity check, and retrying. That is the best-supported explanation for the slowness so far. The first run was probably the same thing, and the missing `.bin` suggests it was cut short; it was not logged, so that is unconfirmed. After the install finished, `npm run lint` passed (exit 0, 69 s wall time including shell startup).

## Cause

**Suspected cause (unverified).**

- Corrupted tarballs: either a bad or truncated npm cache entry, or something on the network path (proxy, VPN, or scanning software) altering downloads. The log does not say which.
- File-system scanning on the many small files npm writes.
- `npm ci` deletes and rewrites `node_modules`, so a partial or interrupted run leaves a broken tree.

## Fix

**Status in `SLOW-THINGS.md`.** Open, lead found

**Process change.**

- Do not pipe install output through `Select-Object -Last N`. Write it to a log file and read the log.
- Check for a working install before installing: `Test-Path node_modules\.bin\oxlint.cmd`. An existing worktree that already has a working `node_modules` is cheaper to use than a new one.
- Consider a junction from a new worktree's `node_modules` to an existing one when `package-lock.json` is identical. Verify the lockfiles match first (`git diff --no-index` or compare hashes).
- Test whether the npm cache is warm and on the same drive: `npm config get cache`.
- Because of the corrupted-tarball retries, run `npm cache verify` (or `npm cache clean --force`) and re-time `npm ci`. If the retries come back, check whether a proxy, VPN, or scanner is touching npm downloads. Check the registry setting with `npm config get registry`.
- Run `npm ci` in the background from the start and give the agent something else to do. Never run it with a foreground wait.

**World-class solution.** Teams that run many worktrees, or many agents, stop paying a full install per checkout:

- pnpm stores each package version once and links it into every project. With `virtualStoreType: global`, a new worktree's `node_modules` holds only symlinks, so it installs almost instantly. pnpm documents this setup for [git worktrees and multi-agent development](https://pnpm.io/git-worktrees) (see also [Motivation](https://pnpm.io/motivation)). The store and the worktrees must be on the same volume.
- If the repo stays on npm, put the npm cache on the Dev Drive (`setx /M npm_config_cache D:\packages\npm`), as the [Dev Drive guide](https://learn.microsoft.com/en-us/windows/dev-drive/) recommends. A healthy local cache also removes the corrupted-tarball retries.
- In CI, `actions/setup-node` with `cache: npm` (Synapse already does this) restores the download cache, so `npm ci` only extracts files.

See item 12 for the ENOTEMPTY failure seen on 2026-10-28.
