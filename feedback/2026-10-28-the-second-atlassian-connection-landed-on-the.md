---
title: "The second Atlassian connection landed on the wrong site"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: setup
cost: "About 6 turns"
cause: suspected
fix-target: "session setup: check the Atlassian site after sign-in"
savings: "About six turns per wrong sign-in"
source: "adlc/SLOW-THINGS.md item 28"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 28, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-006).** Both Cursor Atlassian connections returned only `datasensesoftware`. The MCP settings screen said "authenticated", but the token's site list did not include OneStream; a call using the OneStream hostname returned "Cloud id ... isn't explicitly granted by the user". The account (`@onestreamsoftware.com`) was correct; the consent had granted the wrong site. It took about six turns.

## Cause

**Cause (suspected).** The browser sign-in reused an existing Atlassian session and skipped the site picker.

## Fix

**Status in `SLOW-THINGS.md`.** Workaround

**Process change.** ADLC uses the DataSense connection only for now. To fix: revoke the grant under Atlassian connected apps, sign in again, and pick the site on the consent screen. Add to the ADLC setup checklist: right after any Atlassian sign-in, call `getAccessibleAtlassianResources` and run one read-only query against the target site. "Authenticated" does not show which site is granted.

**World-class solution.** Atlassian's OAuth 2.0 (3LO) consent applies only to the sites the user selects on the consent screen, and the `accessible-resources` endpoint returns exactly the sites a token can use. Atlassian tells apps to call it because grants change over time ([Atlassian: OAuth 2.0 (3LO) apps](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/)).

**Expected savings.** About six turns per wrong sign-in.
