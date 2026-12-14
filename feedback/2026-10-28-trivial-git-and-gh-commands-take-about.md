---
title: "Trivial git and gh commands take about 90 seconds"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: pr-verification
cost: "~40-90 s each; ~60 s fixed per shell launch"
cause: suspected
fix-target: "Ben's Windows laptop: shell startup and scanner exclusions"
savings: "About 1 min per command, several commands per check (from the ranked summary)"
related:
  - "2026-10-28-timings-on-a-loaded-laptop-are-too.md"
source: "adlc/SLOW-THINGS.md item 1"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 1, logged in the session "Verify PR 188 passes lint, in a new worktree".

**Context.** Task was to confirm [synapse PR 188](https://github.com/DataSenseSoftware/synapse/pull/188) passes the linter and to create a worktree from its branch (`bdegrieck/XF-18076-forecast-analytics-v2`). Windows 11, PowerShell, the Cursor shell tool. Shell working directory was `C:\dev\repos\ai-shared`.

**Observed.**

- `gh pr view 188 --json ...` ran 89 s.
- `git worktree list; git branch --show-current; git status --short` ran 90 s in the main synapse checkout.
- Both exceeded the shell tool's 30 s foreground limit and were sent to the background, so the agent got no output and needed an extra turn to read it from the terminal file.
- Same day, the Synapse timing audit saw about 60 s of fixed overhead on every shell launch, measured as the gap between the tool call and the stopwatch inside the shell, with total CPU near 85% before any test ran (`timing.md`, "Environment and caveats"; see item 18).
- Same day, in the ADLC setup session (merged from `BOTTLENECKS.md` B-002): a prerequisite loop with `Get-Command` plus `gh auth status` took 38.7 s; `claude mcp list` plus a plugin-folder read 45.9 s; listing `~/.cursor` 79 s; `git worktree list` across five repos about 40 s; `claude mcp add` 43 s. It recurred many times during setup, the worktree audit, and the cleanup. Two more suspects from that session: conda init in the PowerShell profile, and network health checks inside `claude mcp list` and `gh auth status`.

## Cause

**Suspected cause (unverified).** Candidates, not confirmed:

- Antivirus real-time scanning of the repo and `node_modules`.
- PowerShell profile load time.
- Other heavy local processes (Docker, local OneStream/Xperiflow stack).
- Large repo with many worktrees (12 are registered for synapse, one `locked`, one `prunable`).

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause unknown

**Process change.**

- Measure before guessing. Run these once and record the results here:
  - `Measure-Command { git status }` in the synapse checkout
  - `Measure-Command { gh --version }`
  - `powershell -NoProfile -Command "Measure-Command { git status }"` to separate profile cost from git cost
- If Defender is the cause, add exclusions for `C:\dev\repos` and the npm cache.
- Prune dead worktrees: `git worktree prune` for the `prunable` entry. Fewer registered worktrees makes `git status` and `git worktree list` cheaper.
- In skills, default `block_until_ms` for git/gh calls to at least 90000 so the agent waits instead of backgrounding and re-reading.
- Batch several probes into one shell call, and skip network-checking commands (`gh auth status`, `claude mcp list`) unless the task needs them.
- Add a pre-flight step to `using-adlc` that runs the whole prerequisite check once and caches the result for the session (B-002).

**World-class solution.** Fast teams keep shell and git calls in the sub-second range by fixing the platform instead of padding timeouts:

- Keep code on a trusted [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) (ReFS). On a trusted Dev Drive, Defender runs in [performance mode](https://learn.microsoft.com/en-us/defender-endpoint/microsoft-defender-endpoint-antivirus-performance-mode), which scans after the file opens instead of blocking the open. This machine runs SentinelOne, which does not use Defender's performance mode, so the equivalent is an "Interoperability" path exclusion for the dev folders, approved by IT. [Guardz summary of SentinelOne exclusion modes](https://support.guardz.com/en/articles/13429787-additional-notes-for-exclusion-configuration-via-sentinelone-console). Do not exclude `node.exe` or `npm` themselves; [SentinelOne advises against it](https://www.sentinelone.com/blog/securing-the-supply-chain-how-sentinelones-ai-edr-stops-the-axios-attack-autonomously/).
- Turn on git's built-in file system monitor and untracked cache (`git config core.fsmonitor true`, `git config core.untrackedCache true`). GitHub measured `git status` falling from 17-85 s to under 1 s on large worktrees ([GitHub blog](https://github.blog/engineering/infrastructure/improve-git-monorepo-performance-with-a-file-system-monitor/)). Git for Windows also recommends `core.fscache true` ([Git for Windows: diagnosing performance](https://gitforwindows.org/diagnosing-performance-issues.html)).
- Find the slow part of PowerShell startup with Microsoft's [startup troubleshooting guide](https://learn.microsoft.com/en-us/powershell/scripting/dev-cross-plat/performance/startup-performance): profile scripts, modules on a redirected or OneDrive path, and antivirus scanning are the usual causes.
- Keep one long-lived shell per agent instead of starting a new PowerShell for every command. Startup cost is then paid once.
