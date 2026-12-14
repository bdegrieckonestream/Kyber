---
title: "Whole MCP tool-schema dumps flood the context"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: setup
cost: "70.9 KB, 964 lines per dump"
cause: measured
fix-target: "MCP tool lookup: one tool or a pattern, never a whole namespace"
savings: "Tens of thousands of tokens and a few re-reads per discovery"
source: "adlc/SLOW-THINGS.md item 30"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 30, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-009).** Listing the whole Atlassian MCP namespace with `GetDynamicTools` wrote a 70.9 KB, 964-line file. Reading it in one go wastes context, and a worker had to be told how to read it in pieces.

## Cause

**Cause.** The namespace has dozens of tools, each with a long schema.

## Fix

**Status in `SLOW-THINGS.md`.** Workaround (look up one tool)

**Process change.** Look up one tool at a time (`toolName`) or search by pattern (current workaround). Keep the exact Jira call shapes in the `adlc-jira-operations` skill so nobody has to re-read the dump.

**World-class solution.** Load tool definitions on demand. Anthropic recommends progressive disclosure: a `search_tools` tool with a detail-level parameter, or tools presented as files the agent reads only when needed. In its example this cut token use from 150,000 to 2,000, a 98.7% saving ([Anthropic: code execution with MCP](https://www.anthropic.com/engineering/code-execution-with-mcp)).

**Expected savings.** Tens of thousands of tokens and a few re-reads per discovery.
