---
title: "npm ci failed 3 times with ENOTEMPTY, then a repair npm install took 340 seconds"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: investigation
cost: "About 21.5 min total"
cause: suspected
fix-target: "synapse install: scanner exclusion and a shared package store"
savings: "About 20 minutes on a bad day like this one"
related:
  - "2026-10-28-npm-ci-in-a-new-worktree-is.md"
  - "2026-10-28-dropped-agent-connections-leave-orphaned-processes-that.md"
source: "adlc/SLOW-THINGS.md item 12"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 12, logged in the session "Synapse verification speed audit".

**Context.** A timing agent measured Synapse's verification commands in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). A second agent diagnosed the static checks. It ran each tool directly and through `npm run`, turned parts on and off in back-to-back pairs, and repeated each variant at least twice. Vitest from the timing agent kept the CPU at 100% for most of the session. The full write-up, with measurement tables and the proposed config diffs (not applied), is in that worktree at `docs/worklog/2026-10-28-test-speed-audit/format-lint-speed.md`.

Load mattered more than any setting. In a quieter window, the same commands ran 3 to 6 times faster than in the timing agent's runs (Prettier 22 s against 121 s). Two Cursor helper processes had used 600 s and 544 s of CPU since the afternoon: the Pyright language server and an extension host.

**Observed.** The timing agent's install logs, in the audit worktree under `docs/worklog/2026-10-28-test-speed-audit/raw/`:

- `npm ci`: 31.8 s, failed with `ENOTEMPTY: directory not empty, rmdir ...\node_modules\lodash-es`.
- `npm ci`: 578.7 s, exit 1, with 55 `tarball data ... seems to be corrupted. Trying again.` warnings.
- `npm ci`: 56.8 s, ENOTEMPTY.
- `npm ci`: 282.7 s, ENOTEMPTY, with 6 `EPERM`/`EBUSY` lines under `npm warn cleanup Failed to remove some directories`.
- Repair `npm install`: 340.1 s, "added 974 packages in 6m".

In total, about 21.5 minutes to get one working `node_modules`.

**Update, same day, from `timing.md` ("Install").** The timing agent's own notes add four facts:

- The first ENOTEMPTY (31.8 s) had a known cause: an orphaned `npm ci` from an interrupted earlier session was still writing to the same `node_modules`. Stopping it did not prevent the later two ENOTEMPTY failures, one of them while installing into an empty folder.
- The 578.7 s run failed in `postinstall` (`patch-package`) with `Cannot find module 'ci-info'`. The lockfile lists `patch-package/node_modules/ci-info`, but npm never extracted it.
- Deleting `node_modules` with `rmdir /s /q` took 309 s and left "Access is denied" files, which fits files held open by the scanner.
- The repair `npm install` rewrote `package-lock.json` (optional `@emnapi` wasm entries only), and the agent reverted it.

Orphaned processes from interrupted sessions are their own item now: see item 19.

## Cause

**Suspected cause (unverified).** `npm ci` first deletes `node_modules`. ENOTEMPTY, EPERM, and EBUSY on that delete mean another process still held handles inside the tree. On this machine the likely holders are SentinelOne scanning new files, and Cursor or other tool processes watching the worktree. The corrupted-tarball retries match item 3 and point at the same file-locking layer touching npm's cache. This was not confirmed with a handle dump (`handle.exe`) during a failure.

## Fix

**Status in `SLOW-THINGS.md`.** Open, lead found

**Process change (local fix).**

- Before `npm ci`, stop processes that run from the worktree (dev servers, Vitest, language servers for that folder), including any `npm` left over from an interrupted session (`Get-CimInstance Win32_Process -Filter "Name='node.exe'"` and check `CommandLine` for the worktree path). Delete `node_modules` with `Remove-Item -Recurse -Force` and check it is gone before installing.
- If `node_modules` already exists and the lockfile has not changed, use `npm install --prefer-offline`. It fixes the tree in place instead of deleting it.
- Log each attempt with an exit-code line, as the timing agent did. On ENOTEMPTY, capture `handle.exe <worktree>\node_modules` once so the holder is known, not guessed.

**World-class solution.** Keep repos, worktrees, and package caches on a trusted [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) and point `npm_config_cache` at it. With Defender, a trusted Dev Drive scans asynchronously, so files are not held during install ([performance mode](https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-endpoint-antivirus-performance-mode)). With SentinelOne, the equivalent is an IT-approved Interoperability exclusion scoped to the Dev Drive's dev folders, not to `node.exe` ([exclusion modes](https://support.guardz.com/en/articles/13429787-additional-notes-for-exclusion-configuration-via-sentinelone-console)). One user measured `yarn install` going from 22 s on NTFS to 9.8 s on a separate ReFS volume ([Windows-Dev-Performance#17](https://github.com/microsoft/Windows-Dev-Performance/issues/17)). Teams with many worktrees also stop deleting and rewriting `node_modules` per worktree: pnpm's global virtual store makes a new worktree's install nearly free ([pnpm + git worktrees](https://pnpm.io/git-worktrees)). Windows CI pipelines that cannot fix the lock wrap `npm ci` in a delete-and-retry loop ([example](https://github.com/dyad-sh/dyad/pull/2657)). That hides the cause, so it is a fallback only.

**Expected savings.** About 20 minutes on a bad day like this one. A normal warm-cache install should then take 1 to 3 minutes, and a pnpm global-store worktree install should take seconds.
