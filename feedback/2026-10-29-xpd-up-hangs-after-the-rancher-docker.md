---
title: "xpd up hangs after the Rancher Docker proxy dies"
date: 2026-10-29
author: agent
status: open
category: bottleneck
severity: high
task-type: local-environment
cost: "6.0 min hung on \"Starting Rancher Desktop\"; 20 min wall clock to start the containers another way"
cause: measured
fix-target: "xpd up: bound each docker call, no second rdctl start"
savings: "About 6 min of a hung start, once the engine has already come up (from the ranked summary)"
source: "adlc/SLOW-THINGS.md item 36"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 36, which has no log section; this entry comes from its summary-table row and ranked-summary line. The source gives no date; this entry uses the last logged session's.

**Observed.** 6.0 min hung on "Starting Rancher Desktop"; 20 min wall clock to start the containers another way. Blocks: Starting local Xperiflow.

**Ranked summary.** **`xpd up` hangs after the Rancher Docker proxy dies** ([item 36](2026-10-29-xpd-up-hangs-after-the-rancher-docker.md)). Bound each `docker` call, and do not call `rdctl start` again on a Hyper-V socket timeout. Saves about 6 minutes of a hung start, once the engine has already come up.

## Cause

Measured, per the summary table ("cause measured"): the Rancher Docker proxy dies and `xpd up` keeps waiting on it. The measurement details are not in `SLOW-THINGS.md`.

## Fix

**Status in `SLOW-THINGS.md`.** Open, cause measured, fix proposed

Bound each `docker` call, and do not call `rdctl start` again on a Hyper-V socket timeout.
