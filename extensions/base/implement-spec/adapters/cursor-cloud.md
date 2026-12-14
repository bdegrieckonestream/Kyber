# Adapter: Cursor Cloud

Part of Kyber's build playbook ([../SKILL.md](../SKILL.md)). The isolation unit is one cloud worker per ticket: its own VM, clone and branch, which is what a worktree plus a fresh context gives locally. Don't create a worktree inside the VM. Shared rules are in [../run-rules.md](../run-rules.md).

The orchestrator may be a cloud agent or a local session. A local session uses this adapter for the spawns that go to the cloud and [local-worktree](local-worktree.md) for the rest.

**Concurrency cap: 3** cloud workers at once. Only a person raises it. Each push starts CI, so more workers cost more CI runs.

Spawn with the `Task` tool in the background (`environment: "cloud"`, with `cloud_base_branch` set to the worker's start point), or a cloud coordinator's equivalent call. Check the live tool's schema before the first spawn.

## Requirements

- The cloud environment holds every code repo in the run and the spec repo.
- Workers can read their ticket through the `ticket-tracker` slot (its skill and any tracker access it needs are on the VM). A worker that can't read it stops and reports; never paste ticket text into the kickoff as a workaround.
- Branch names carry the environment's required prefix and suffix, in lowercase.

## prepare

For each code repo in the run:

1. `git fetch origin <base>`. For `integration`, create the integration branch from `origin/<base>` and push it before any spawn: a cloud worker's start point must be on the remote. You own it and are the only one who pushes to it.
2. Set up the run directory ([run-rules](../run-rules.md#run-directory)). Cloud VMs share no disk, so a local path is useless to workers: use the Project store or the repo notes fallback, and push the notes before spawning.
3. Make sure the spec is pushed at the ref in each ticket's `Spec:` line.

## spawn

For each frontier ticket, within the cap, one fresh cloud worker, never a fork (a fork inherits your transcript):

- Start point: the integration branch, the blocker's ticket branch (`stacked`) or the base (`independent`, or a `stacked` root). When the environment holds several repos, name the target repo in the kickoff.
- Kickoff: [../worker-brief.md](../worker-brief.md), plus `Push: yes, your ticket branch only, after every commit`. The VM snapshot can be hours old, which is why the brief's fetch and base checks come first.
- For a ticket that checks against another repo's work in progress, tell the worker to fetch that repo's branch and check out the SHA read-only (detached).
- Record the worker id, its start time and its stuck-after time in the ledger.

## land

For `integration`, serially, in your clone:

```bash
git fetch origin <ticket branch> <integration branch>
git checkout <integration branch>
git merge --ff-only origin/<ticket branch>
git push origin <integration branch>
```

If it isn't a fast-forward, send the same worker a follow-up to merge the integration tip, resolve and push again. Then mark the ledger row `built` and recompute the frontier.

For `stacked` and `independent`, land is the worker's push; fetch and check the pushed SHA matches its report.

## Liveness

A cloud worker's sign of life is its pushes and its messages. When the environment offers a timer or wake-up tool, set one for the earliest stuck-after time among running workers, and probe every worker when it fires; otherwise probe each time a worker finishes. Judge each worker by its pushes, never by its status text alone, because a worker can show as running while stalled. Resume or replace as the worker brief's orchestrator section says.

## PRs

Open them at the PR step with the environment's PR tool (in a Cursor cloud agent, `ManagePullRequest`, draft when `pr.draft` is on), heads and bases per [run-rules](../run-rules.md#prs).

## cleanup

Nothing local to remove. Stop any worker still running. Leave remote ticket branches in place: each worker created its own, and the orchestrator never deletes branches it didn't create. List them in the final report for a person to delete after review.
