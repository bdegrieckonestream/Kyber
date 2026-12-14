---
title: "Prettier format:check takes about 2 minutes"
date: 2026-10-28
author: agent
status: open
category: bottleneck
severity: medium
task-type: investigation
cost: "121 s (22 s quiet)"
cause: measured
fix-target: "synapse format:check: switch Prettier to oxfmt"
savings: "About 120 s per full local verification at the timing agent's load, or about 21 s quiet"
source: "adlc/SLOW-THINGS.md item 8"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 8, logged in the session "Synapse verification speed audit".

**Context.** A timing agent measured Synapse's verification commands in worktree `C:\dev\worktrees\synapse\test-speed-audit` (base `6b71f02`). A second agent diagnosed the static checks. It ran each tool directly and through `npm run`, turned parts on and off in back-to-back pairs, and repeated each variant at least twice. Vitest from the timing agent kept the CPU at 100% for most of the session. The full write-up, with measurement tables and the proposed config diffs (not applied), is in that worktree at `docs/worklog/2026-10-28-test-speed-audit/format-lint-speed.md`.

Load mattered more than any setting. In a quieter window, the same commands ran 3 to 6 times faster than in the timing agent's runs (Prettier 22 s against 121 s). Two Cursor helper processes had used 600 s and 544 s of CPU since the afternoon: the Pyright language server and an extension host.

**Observed.** Timing agent: 143, 121, 122, and 120 s (median 121 s). Calling Prettier directly, without npm: median 37.8 s at full CPU and 22.5 s in a quieter window. It checks 676 files, the right set: `.next/`, `coverage/`, test reports, and the generated SDK are all ignored.

## Cause

**Cause (measured).**

- The legacy Prettier CLI works on one file at a time, on one core, and resolves the config for every file.
- `@trivago/prettier-plugin-sort-imports` parses every file a second time with Babel. Turning it off cut a paired run from 37.8 and 35.1 s to 21.7 and 27.9 s, so it is about a third of the time.
- `format:check` does not use `--cache`. A warm cache cut it to 15.9 s.
- The experimental CLI refuses the current config (`Non-string plugin specifiers are not supported yet`), because `prettier.config.mjs` imports the plugin object instead of naming it.
- CPU contention multiplies all of the above.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause measured, fix proposed

**Process change (local fix).** Replace Prettier with oxfmt, which `@onestack/config` 3 already exports as `createOxfmtConfig`. Set `"format:check": "oxfmt --check \"**/*.{ts,tsx,js,jsx,mjs,mts,json}\""`, add an `oxfmt.config.ts` that calls `createOxfmtConfig()`, swap `prettier --write` for `oxfmt` in `.lintstagedrc.json` and `format.yml`, and drop the trivago plugin. Measured: 0.7 to 2.0 s for 903 files, of which under 0.3 s is formatting work. It is a one-time reformat: with the OneStack config, 561 files differ, including Markdown and YAML. Interim, if oxfmt has to wait: name the plugin as a string (`plugins: ['@trivago/prettier-plugin-sort-imports']`) and add `--cache --cache-strategy content --cache-location node_modules/.cache/prettier/.prettiercache`.

**World-class solution.** Fast teams use a native formatter. oxfmt passes 100% of Prettier's JS/TS conformance tests and has import sorting built in ([oxfmt beta](https://oxc.rs/blog/2026-02-24-oxfmt-beta), [built-in sorting](https://oxc.rs/docs/guide/usage/formatter/beyond-prettier)). oxc's benchmark puts it about 50x faster than Prettier on a real repo ([bench-formatter](https://github.com/oxc-project/bench-formatter/)). Biome matches Prettier's output in 97% of cases ([Biome](https://biomejs.dev/introduction/comparison-with-other-tools/)). Teams that stay on Prettier use the parallel, cached experimental CLI, which cut Babel's monorepo check from 29 s to 1.3 s ([Prettier CLI deep dive](https://prettier.io/blog/2023/11/30/cli-deep-dive)), and format only changed files in hooks.

**Expected savings.** About 120 s per full local verification at the timing agent's load, or about 21 s quiet. About 20 to 50 s per CI run.
