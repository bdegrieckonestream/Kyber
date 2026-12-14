---
title: "Agents create worktrees inside the product repo"
date: 2026-10-28
author: agent
status: open
category: slow
severity: high
task-type: setup
cost: "Unmeasured; every agent-created worktree"
cause: measured
fix-target: "worktree skills: create worktrees only under C:\\dev\\worktrees"
savings: "Unmeasured per worktree"
related:
  - "2026-10-28-git-worktree-add-took-about-74-seconds.md"
  - "2026-10-28-npm-ci-in-a-new-worktree-is.md"
  - "2026-10-28-prettier-format-check-takes-about-2-minutes.md"
  - "2026-10-28-oxlint-takes-about-40-seconds.md"
  - "2026-10-28-eslint-takes-about-45-seconds-to-run.md"
  - "2026-10-28-typecheck-takes-36-to-69-seconds-and.md"
  - "2026-10-28-npm-ci-failed-3-times-with-enotempty.md"
  - "2026-10-28-worktree-removal-is-slow-and-an-aborted.md"
source: "adlc/SLOW-THINGS.md item 31"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 31, logged in the session "Worktree root is the wrong folder".

**Context.** Benjamin DeGrieck asked for worktrees to live in `C:\dev\worktrees`, and for a check of whether a new agent session or a worktree command can be forced there. Windows 11, PowerShell. The ADLC log and the plugin live in `C:\Users\bdegrieck\Downloads\bundle\adlc`. The Cursor port of the same skills lives in `C:\Users\bdegrieck\.cursor`.

**Observed.**

- Benjamin DeGrieck, 2026-10-28: worktrees must live in `C:\dev\worktrees`, not under `C:\dev\repos\ai-xperiflow` or a sibling product repo. He called this a recurring cost. Agents and the ADLC docs keep choosing a different folder.
- This workspace already includes `C:\dev\repos\ai-xperiflow\synapse-worktrees\bdegrieck\forecast-react-rollover`. Cursor's window-profile map also lists checkouts under `C:\dev\repos\ai-xperiflow\xperiflow-worktrees\` and `C:\dev\repos\ai-solutions\ais-for-worktrees\` (`%APPDATA%\Cursor\User\globalStorage\storage.json`). That file was not a full inventory.
- Item 2 in this log still told agents to create worktrees at `synapse-worktrees/bdegrieck/<name>`. Retracted in the update on that item.
- The standard location is `C:\dev\worktrees\<repo>\<branch-leaf>` (for example `C:\dev\worktrees\synapse\test-speed-audit`). Agents created the test-speed-audit worktree (items 8-11) in the wrong place, `C:\dev\repos\ai-xperiflow\synapse-worktrees\bdegrieck\test-speed-audit`, and it was moved on 2026-10-28. `git worktree move` failed with "Permission denied" on every retry. No process was running from the tree, but SentinelOne or another tool held directory handles in `node_modules`, `src`, `docs`, and `.next`. A `robocopy /E /MT:16` copy (88,058 files, 3.06 GB, 89 s) plus `git worktree repair` kept `node_modules` and the uncommitted files. Deleting the old copy (`rd /s /q`) took 101 s. Raw logs under `raw/` still show the old path, because that is where those runs happened.
- Measured the same day, read-only:
  - PowerShell `Resolve-Path ~` is `C:\Users\bdegrieck`. `HOME` was empty. `USERPROFILE` is `C:\Users\bdegrieck`. So `~/worktrees` is `C:\Users\bdegrieck\worktrees`, and that directory does not exist.
  - `C:\dev\worktrees` exists. Its top level is `synapse` and `_backups`.
  - `C:\Users\bdegrieck\.cursor\worktrees` exists. That is where Cursor's own `/worktree` checkouts go.
  - `git -C C:\dev\repos\ai-xperiflow\synapse config --show-origin --get-regexp "worktree|gtr|^alias\."` printed nothing (exit 1). `Get-Command git-gtr, gtr` found neither command.
- Time spent putting a tree in the wrong place: unmeasured this session. Once a tree is there and gets a `node_modules`, the measured follow-on costs are the install (items 3 and 12, about 6 to 21 min) and the delete (item 21, tens of minutes, about 19 GB).

## Cause

**Cause (measured).** Nothing on this machine forces the path, and the written instructions name three different places.

- Canonical plugin, prose only: `CLAUDE.md` says "Always use: `~/worktrees/<repo-name>/<branch-name>/`" and `git worktree add ~/worktrees/<repo>/<branch>`. `skills/execution-orchestration/SKILL.md` says `git gtr new` and "Directory convention: `~/worktrees/<repo-name>/<branch-slug>/`". `EXECUTION_WORKFLOW.md` shows `gtr` returning `~/worktrees/repo/...`. On this PC that tilde is `C:\Users\bdegrieck`, not `C:\dev`.
- `docs/CONFIGURATION.md` documents `worktrees.base_path` (default `~/worktrees`) in `.claude/adlc.local.md`. A search of the plugin found that key only in `CONFIGURATION.md`. No skill, hook, or script reads it.
- `git gtr` is what that skill tells agents to run. It is not installed. Its own default, when the key is unset, is `<repo-name>-worktrees` as a sibling of the repo (`gtr.worktrees.dir`; env `GTR_WORKTREES_DIR`). For synapse that sibling is `C:\dev\repos\ai-xperiflow\synapse-worktrees`.
- Cursor port, also prose, and a different path: `C:\Users\bdegrieck\.cursor\skills\using-adlc\SKILL.md`, `execution-orchestration\SKILL.md`, `execution-orchestration\references\git-protocol.md`, `babysitting-prs\SKILL.md`, and `addressing-pr-feedback\SKILL.md` all say `C:\Users\bdegrieck\worktrees\<repo>\<branch>`. `adlc-docs\docs\CONFIGURATION.md` says "Not configurable." `commands\adlc-clean-worktrees.md` refuses to remove anything outside that folder, so a tree at `C:\dev\worktrees` is "not managed by ADLC."
- The user hook `C:\Users\bdegrieck\.cursor\hooks.json` matches `git commit`, `git push`, and `gh pr create` only. It does not see `git worktree add`. `session-bottlenecks.js` injects bottleneck-log text and does not mention a worktree root.
- Cursor's product worktrees (`/worktree`, `/best-of-n`, `agent --worktree`) are a third root: `~/.cursor/worktrees`. The [CLI docs](https://cursor.com/docs/cli/using) say that path. The [worktrees page](https://cursor.com/docs/configuration/worktrees) configures setup scripts and cleanup (`cursor.worktreeMaxCount`, `cursor.worktreeCleanupIntervalHours`) and has no base-path key. User `settings.json` has no worktree key. Forum staff, still as of 2026-05-18: the path is hardcoded, and the workaround is a symlink or junction ([Configure Worktree Location](https://forum.cursor.com/t/configure-worktree-location/149222)).
- `ben-datasense-workflows` skills mention a worktree only as a place to run `git status`. They do not name a directory.
- Git itself has no default directory. `git worktree add` requires a `<path>` ([git-worktree](https://git-scm.com/docs/git-worktree)).

**Suspected cause (unverified).** The existing `synapse-worktrees` and `xperiflow-worktrees` folders were created by agents following item 2, copying a folder already in the workspace, or following `gtr`'s sibling default. This session did not watch a create command.

## Fix

**Status in `SLOW-THINGS.md`.** Open, fix proposed

**Process change.** Not applied.

- Force the shell command, for every session and for every skill: add a `beforeShellExecution` hook (new script beside `C:\Users\bdegrieck\.cursor\adlc-hooks\verify-guard.js`, matcher for `git worktree add` in `C:\Users\bdegrieck\.cursor\hooks.json`). Deny unless the path is under `C:\dev\worktrees`. Do not gate it on executor state. `verify-guard.js` stays as it is.
- So the skills emit that path, change the hardcoded root in the Cursor copies of `using-adlc`, `execution-orchestration` (including `references/git-protocol.md`), `babysitting-prs`, `addressing-pr-feedback`, and `commands/adlc-clean-worktrees.md`. In the plugin, change `CLAUDE.md`, `skills/execution-orchestration/SKILL.md`, and `EXECUTION_WORKFLOW.md`, and make `execution-orchestration` read `worktrees.base_path` instead of ignoring it. Set that key to `C:\dev\worktrees` where a local config is actually loaded. Do not write `~/worktrees` on this machine.
- One line in `session-bottlenecks.js` so every new session is told the root even when it never opens those skills. That steers. It does not force.
- Cursor's own `/worktree` root cannot be set. A junction from `C:\Users\bdegrieck\.cursor\worktrees` to `C:\dev\worktrees` is the workaround the Cursor staff post describes. It does not stop `git worktree add` into the product repo.
- `ben-datasense-workflows` needs no path edit.

**World-class solution.** Pass an absolute path. Git will not pick one for you: `git worktree add` takes `<path>` and has no base-directory setting ([git-worktree](https://git-scm.com/docs/git-worktree)). Tools that wrap it make the directory explicit config with a safe default outside the repo. `gtr` does this with `gtr.worktrees.dir` or `GTR_WORKTREES_DIR`; left unset, its default is a sibling `<repo-name>-worktrees` folder, which is the layout to avoid ([gtr configuration](https://github.com/coderabbitai/git-worktree-runner/blob/main/docs/configuration.md)). Cursor's built-in worktrees are fixed at `~/.cursor/worktrees` ([CLI worktrees](https://cursor.com/docs/cli/using)); staff confirmed there is still no setting, and a junction is the workaround ([forum thread](https://forum.cursor.com/t/configure-worktree-location/149222)).

**Expected savings.** Unmeasured per worktree. Stops the next in-repo checkout from paying the install and delete costs in items 3, 12, and 21. Happens once per worktree an agent creates, across sessions.
