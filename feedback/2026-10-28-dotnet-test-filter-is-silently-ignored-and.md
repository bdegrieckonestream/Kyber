---
title: "dotnet test filter is silently ignored and the whole suite boots OneStream"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: setup
cost: "Minutes per accidental full run (unmeasured)"
cause: measured
fix-target: "ais-sdk-sensibleai tests: just recipes with MTP filters"
savings: "Minutes per accidental full run (unmeasured), plus the turns spent deciding whether it hung"
related:
  - "2026-10-28-agents-run-the-full-test-suite-instead.md"
source: "adlc/SLOW-THINGS.md item 27"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 27, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-001).** `ais-sdk-sensibleai`'s `SensibleAI.Dataflow.Tests` is xUnit v3 on Microsoft.Testing.Platform (MTP). The VSTest `--filter "FullyQualifiedName~X"` flag is ignored there, so a "narrow" run executes the whole integration suite, which boots OneStream against a live database and can look hung for minutes. Documented in that repo's `AGENTS.md`. No occurrence logged beyond the discovery.

## Cause

**Cause.** Wrong filter syntax for the test platform, and nothing warns that the filter had no effect.

## Fix

**Status in `SLOW-THINGS.md`.** Workaround (MTP filters documented)

**Process change.**

- Use the MTP filters after `--` (`-- --filter-class "*MyTests"`, `--filter-namespace`, `--filter-method`), or run the built test exe directly (current workaround).
- Expose narrow runs as `just` recipes (`just test-class <name>`, `just test-unit`) so agents never hand-write the filter, and have `executing-tasks` prefer them (the same pattern as item 15).
- Before a narrowed run, `--list-tests` it once to confirm the selection is small.

**World-class solution.** Make the runner prove what it selected. MTP's `--list-tests` lists the tests without running them, `--minimum-expected-tests` fails a run that executed fewer tests than expected, and since MTP 2.4 an unknown option suggests the right one ([Microsoft Learn: MTP CLI options](https://learn.microsoft.com/en-us/dotnet/core/testing/microsoft-testing-platform-cli-options)).

**Expected savings.** Minutes per accidental full run (unmeasured), plus the turns spent deciding whether it hung.
