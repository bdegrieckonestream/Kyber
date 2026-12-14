---
title: "ESLint takes about 45 seconds to run one rule"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: investigation
cost: "49 s (14-19 s quiet)"
cause: measured
fix-target: "synapse lint: move the ESLint rule into Oxlint"
savings: "About 45 to 50 s per local verification and per CI run (about 17 s quiet), plus two fewer devDependencies"
source: "adlc/SLOW-THINGS.md item 10"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 10, logged in the session "Synapse verification speed audit".

**Context.** A timing agent measured Synapse's verification commands in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). A second agent diagnosed the static checks. It ran each tool directly and through `npm run`, turned parts on and off in back-to-back pairs, and repeated each variant at least twice. Vitest from the timing agent kept the CPU at 100% for most of the session. The full write-up, with measurement tables and the proposed config diffs (not applied), is in that worktree at `docs/worklog/2026-10-28-test-speed-audit/format-lint-speed.md`.

Load mattered more than any setting. In a quieter window, the same commands ran 3 to 6 times faster than in the timing agent's runs (Prettier 22 s against 121 s). Two Cursor helper processes had used 600 s and 544 s of CPU since the afternoon: the Pyright language server and an extension host.

**Observed.** Timing agent: median 49.2 s. Quiet window: 14.3 and 19.4 s. `eslint.config.mjs` exists only for `@next/next/no-location-assign-relative-destination`, and `TIMING=all` puts that rule at 55.7 ms for the whole repo.

## Cause

**Cause (measured).** Nearly all of the time goes to starting Node, loading ESLint, `typescript-eslint`'s parser, and the Next plugin, and parsing about 900 files. `--cache` is not used. A warm content cache took 13.4 and 23.2 s; much of the cost is loading the tools.

## Fix

**Status in `SLOW-THINGS.md`.** **Landed (unpushed) 2026-10-28**, `cf9872f5`: the rule runs in Oxlint as the `next-eslint` JS plugin; ESLint, typescript-eslint, `eslint.config.mjs`, `lint:eslint`, and the CI step removed. `lint` + `lint:eslint` 19.2 s to `lint` 3.3 s (median of 2-3). Same 3 findings in 910 files from both tools

**Process change (local fix).** Run the rule in Oxlint through its ESLint-compatible plugin loader, under an alias so it does not clash with Oxlint's native `nextjs` plugin. Add `{ name: 'next-eslint', specifier: '@next/eslint-plugin-next' }` to `jsPlugins`, `globals: { location: 'readonly', window: 'readonly' }`, and the rule `'next-eslint/no-location-assign-relative-destination': 'error'`. Then delete `eslint.config.mjs`, the `lint:eslint` script, the CI step, and the `eslint` and `typescript-eslint` devDependencies. Verified on a probe file: both tools report the same two errors. Interim: `eslint --max-warnings=0 --cache --cache-strategy content --cache-location node_modules/.cache/eslint/`.

**World-class solution.** Use one linter per repo, and cache what remains. Oxlint's JS-plugin API covers almost all of ESLint v9's, so most ESLint plugins load unchanged ([Oxlint JS plugins](https://oxc.rs/docs/guide/usage/linter/js-plugins)). Node.js moved 98 JS rules to Oxlint and went from 1 min 43 s to 21 s ([JS plugins alpha](https://oxc.rs/blog/2026-03-11-oxlint-js-plugins-alpha.html)). Teams that keep ESLint cache its results in CI with the `content` strategy; Gatsby went from about 2 min to 6 s ([Enoch Chau](https://enochchau.com/blog/2022/eslint-cache-ci/)).

**Expected savings.** About 45 to 50 s per local verification and per CI run (about 17 s quiet), plus two fewer devDependencies.
