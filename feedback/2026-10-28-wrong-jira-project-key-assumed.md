---
title: "Wrong Jira project key assumed"
date: 2026-10-28
author: agent
status: open
category: slow
severity: low
task-type: setup
cost: "Found at the end of the port"
cause: suspected
fix-target: "session setup: one read-only JQL search for the project key"
savings: "The rework of a port or setup built on the wrong key; one query up front"
source: "adlc/SLOW-THINGS.md item 29"
---

## What happened

From Ben's ADLC `SLOW-THINGS.md`, item 29, logged in the session "ADLC setup, port, and worktree cleanup (merged from BOTTLENECKS.md)".

**Context.** These came from the ADLC setup and Cursor port sessions, the synapse worktree audit and cleanup, and the Synapse audits above. They were first logged in `BOTTLENECKS.md`; the B-numbers are kept for reference. Items 22-26 also include evidence checked on 2026-10-28 around 21:30: `git worktree list` for synapse, the bundle's `hooks/*.sh`, and Synapse's `playwright.config.ts`.

**Observed (B-007).** The ADLC port was written for project `XF`. A read-only check found that `XF` exists but has 0 issues (`project = XF ORDER BY created DESC` returned nothing, twice). `XF-15455` resolves to `AIENG-12618`, and new work is in `AIENG`. Older branch names and notes still use `XF-` keys. This was found at the end of the port instead of the start.

## Cause

**Cause (suspected).** The project key was changed and the old key still resolves.

## Fix

**Status in `SLOW-THINGS.md`.** Open; skills default to `AIENG`

**Process change.** The ported skills default to `AIENG` and read the key from the repo's `## Project Management` section (current workaround). Add a "verify the project key" step at the start of any PM-system work: one read-only JQL search that must return real recent issues. Decide whether old `XF-` keys in branches and docs need mapping.

**World-class solution.** Verify by querying, not by resolving a key. When a Jira space key changes, Atlassian keeps the previous keys so old links, filters, and JQL keep working, and the old key cannot be reused for a new space ([Atlassian: edit a space's details](https://support.atlassian.com/jira-cloud-administration/docs/edit-a-projects-details/)). That is why `XF-15455` still opens. Only a search for recent issues in the project shows where work lives now.

**Expected savings.** The rework of a port or setup built on the wrong key; one query up front.
