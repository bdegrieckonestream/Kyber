---
title: "Rancher Desktop misses its WSL distro when WSL_UTF8 is set"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: high
task-type: local-environment
cost: "About 24 min before the Docker pipe came up"
cause: measured
fix-target: "xpd engine start: launch Rancher Desktop without WSL_UTF8"
savings: "About 24 minutes the next time `xpd up` is run from a Cursor shell that has `WSL_UTF8=1`"
source: "adlc/SLOW-THINGS.md item 32"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 32, logged in the session "Start Docker and the forecast rollover Synapse app".

**Context.** Benjamin DeGrieck asked to start the Docker Xperiflow app and the Synapse app on `bdegrieck/forecast-react-rollover` to test the forecast rollover UI. Windows 11, PowerShell, Rancher Desktop, `xpd up` from `ben-datasense-workflows`.

**Observed.**

- 2026-10-28, from a Cursor shell: `xpd up` printed "Starting Rancher Desktop" at 01:39:09 UTC and exited at 01:44:40 UTC (330 s) with "Docker engine did not become ready within 5 minutes."
- Rancher's `wsl.log` said `Registered distributions:` with no names, then `wsl.exe --import rancher-desktop ...` failed, exit code 4294967295. The captured stdout was UTF-8 bytes decoded as UTF-16 (the log showed `楤瑳楲畢楴湯`, which is the word "Distribution"). `wsl -l -v` from PowerShell still listed `rancher-desktop` and `rancher-desktop-data` as Stopped. Both vhdx files were already on disk.
- The Cursor shell had `WSL_UTF8=1`. It is not set in the User or Machine environment. With the variable removed, `wsl --list --quiet` bytes start `55 00 62 00` (UTF-16 "Ub"). With `WSL_UTF8=1` they start `55 62 75 6E` (UTF-8 "Ubun").
- The installed Rancher `app.asar` `execWSL` captures `wsl.exe` with `encoding` defaulting to `utf16le` and does not pass `WSL_UTF8`. `Start-Process` without `UseShellExecute = $false` did not pass a cleared variable through to Rancher. Launching `Rancher Desktop.exe` with `UseShellExecute = $false` and `WSL_UTF8` removed logged `Registered distributions: Ubuntu,rancher-desktop-data,rancher-desktop` at 02:03:19 UTC. The Docker pipe was ready about two minutes after that.
- Wall time from the first `xpd up` (01:39:09) to that log line (02:03:19) was 24 minutes. Three earlier launches in that window failed the same way.

## Cause

**Cause (measured).** Rancher decodes `wsl --list` as UTF-16. This shell forces UTF-8 via `WSL_UTF8=1`, so the name list parses empty, Rancher tries to import a distro that already exists, and Docker never starts. Confirmed by the byte dumps above and by the successful start after the variable was removed from Rancher's process only.

## Fix

**Status in `SLOW-THINGS.md`.** Open, fix proposed

**Process change.** Not applied. In `ben-datasense-workflows` `scripts/xpd/xpd.ps1` `Start-Engine`, start `Rancher Desktop.exe` with `UseShellExecute = $false` and `WSL_UTF8` removed from that process. Do not set `WSL_UTF8=1` for it. Note the same rule in `sk-xpf-docker` and `os-lumen-orchestrator`, next to the `xpd up` / `rdctl start` steps. `rdctl start` from a parent that has `WSL_UTF8=1` is what failed.

**World-class solution.** `WSL_UTF8=1` is opt-in because older programs still read `wsl.exe` as UTF-16. Microsoft kept UTF-16 as the default for that reason ([WSL issue 4607](https://github.com/microsoft/WSL/issues/4607)). Rancher's current integration code sets `WSL_UTF8: '1'` only on the calls that also treat the text as UTF-8 ([windowsIntegrationManager.ts](https://github.com/rancher-sandbox/rancher-desktop/blob/main/pkg/rancher-desktop/integrations/windowsIntegrationManager.ts)). The distro-registration path in the installed app still defaults to `utf16le`, so the parent environment has to match that decoder.

**Expected savings.** About 24 minutes the next time `xpd up` is run from a Cursor shell that has `WSL_UTF8=1`. Once per engine start, not per command.
