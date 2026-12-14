---
title: "ADLC hooks need bash and jq, run in the session folder, and skip silently without a justfile"
date: 2026-10-28
author: agent
status: open
category: slow
severity: medium
task-type: setup
cost: "Gate silently skipped in Synapse; ~1 s per git command (Cursor port)"
cause: measured
fix-target: "repo verify hooks: a Node stop hook with no bash or jq"
savings: "Per task completion, a gate that really runs in Synapse, catching failures before a 4+ minute CI round trip"
source: "adlc/SLOW-THINGS.md item 25"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 25, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed.**

- The bundle's `hooks/stop-guard.sh`, `session-init.sh`, and `verify-guard.sh` are bash scripts that call `jq`. `jq` is not installed here (`Get-Command jq` returns nothing), so three of the four `babysitting-prs` test suites cannot run and PR polling is unverified on this machine (B-008). `fd` and `pre-commit` are also missing but optional.
- `verify-guard.sh` changes to `CLAUDE_PROJECT_DIR`, the session's folder, not the subagent's worktree. It exits 0 when `just` or a justfile is missing. Synapse has no justfile, so the lint and typecheck gate passes silently there.
- The Cursor port rewrote the hooks in Node (`~/.cursor/hooks.json`). That `beforeShellExecution` hook starts Node on every `git commit`, `git push`, and `gh pr create` in any repo, about 1 s each by the installing worker's report, not re-measured (B-011). It now acts only while a running `.cursor/executor-state/*.json` from the last 48 h exists, and fails open.

## Cause

**Cause.** The plugin targets Linux and macOS toolchains. The fail-open design reports "not applicable" the same way as "passed".

## Fix

**Status in `SLOW-THINGS.md`.** Open (jq); workaround (Node port in Cursor). **Landed (unpushed) 2026-10-28** in Synapse only, `eba63cfc`: repo-level Node stop hooks (`tools/verify/stop-hook.mts`) for Cursor and Claude Code that resolve the repo from the script path, with no justfile or jq

**Process change.**

- One Node adapter for all hooks, with no bash or `jq`. Node is already a prerequisite. Opt-out stays: `hooks: off` in `.cursor/adlc.local.md`.
- Resolve the worktree: use the hook input's `cwd`, then `git rev-parse --show-toplevel`, and fall back to `CLAUDE_PROJECT_DIR` only when neither works.
- When there is no justfile, map `lint`, `typecheck`, and `test` to `package.json` scripts of the same name.
- When a gate skips, say so in the output ("verify-guard: skipped, no justfile or matching script") instead of a silent exit 0.
- Measure the 1 s hook cost. If it matters, match the command in the hook config so Node does not start for unrelated commands.
- Decide whether to install `jq` (`winget install jqlang.jq`) for the `babysitting-prs` tests, or port those scripts to Node; then re-run the tests and record the result here.

**World-class solution.** Hooks receive JSON on stdin and can be written in any language. Claude Code passes `session_id`, `transcript_path`, and `cwd` to every hook, and hooks that fire inside a subagent also get `agent_id` and `agent_type` ([Claude Code hooks reference](https://docs.claude.com/en/docs/claude-code/hooks)). A hook that reads `cwd` checks the worktree the agent is actually in, on any OS.

**Expected savings.** Per task completion, a gate that really runs in Synapse, catching failures before a 4+ minute CI round trip. About 1 s per matching git command if the Node hook is trimmed.
