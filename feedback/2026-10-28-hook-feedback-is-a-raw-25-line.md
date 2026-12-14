---
title: "Hook feedback is a raw 25-line log tail"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: setup
cost: "Unmeasured; no loop breaker in TaskCompleted mode"
cause: measured
fix-target: "repo verify hooks: a short file:line report and a loop breaker"
savings: "Unmeasured"
source: "adlc/SLOW-THINGS.md item 26"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 26, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.**

- When a recipe fails, `verify-guard.sh` returns `tail -25` of its output as the block reason. For `tsc`, Oxlint, and Vitest, the last 25 lines are often the summary rather than the first error's file and line. This is from reading the script and the tools' usual output, not measured.
- The loop breaker reads `stop_hook_active`. Claude Code sends that field to Stop and SubagentStop hooks only; TaskCompleted input carries `task_id`, `task_subject`, and team fields instead ([Claude Code hooks reference](https://docs.claude.com/en/docs/claude-code/hooks)). In `taskcompleted` mode the guard can therefore block every completion attempt while a failure persists.
- Claude Code caps hook output and `additionalContext` at 10,000 characters.

## Cause

**Cause.** A generic text tail instead of parsed results. The loop breaker was written for one hook event and reused for another.

## Fix

**Status in `SLOW-THINGS.md`.** Open in ADLC. **Landed (unpushed) 2026-10-28** in Synapse, `eba63cfc`: one report of at most 40 lines (check, `file:line`, message, rerun command), and the same report blocks at most twice. ADLC's own `verify-guard` is unchanged

**Process change.**

- Parse each tool's output into one block of at most 40 lines: `file:line:col rule message` for the first errors per tool, the total count, and the exact command to rerun one file. Use machine-readable output where the tool has it (Vitest's JSON reporter; `tsc` already prints `file(line,col)`).
- Loop breaker for TaskCompleted: count blocks per `task_id` in a temp file. After two identical failures, allow completion and report "verification still failing" instead of blocking again.

**World-class solution.** CI systems turn tool output into located annotations. GitHub Actions' `::error file={name},line={line},endLine={endLine},title={title}::{message}` command puts each error on the exact line of the file ([GitHub: workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)). Claude Code documents `stop_hook_active` precisely so a hook does not block on a condition that will never resolve ([Claude Code hooks reference](https://docs.claude.com/en/docs/claude-code/hooks)).

**Expected savings.** Unmeasured. Fewer turns to find the error on each failing completion, and no stuck completion loops.
