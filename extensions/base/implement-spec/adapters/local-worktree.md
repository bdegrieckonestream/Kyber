# Adapter: local worktree

Part of Kyber's build playbook ([../SKILL.md](../SKILL.md)). The isolation unit is a git worktree per ticket on this machine, worked by a background subagent with a fresh context. Shared rules are in [../run-rules.md](../run-rules.md).

**Concurrency cap: 1** local worker at a time, because a repo's local stack (containers, ports, a database) usually can't run twice on one machine. Only a person raises it, for repos that need none of that.

Use this adapter when a ticket needs the local Docker stack, gitignored fixtures or local credentials, or when its live lane needs them. Use [cursor-cloud](cursor-cloud.md) for the rest when parallel work matters.

## Where worktrees go

Outside the repo, so they never show up as untracked files: the worktree root the repo's own instructions name, else `../<repo>.worktrees/`. Never inside a product repo.

## prepare

For each code repo in the run:

1. `git fetch origin <base>`. For `integration`, create the integration branch from `origin/<base>` and check it out in its own worktree, `<worktree root>/_integration`, so the main checkout stays free.
2. Push the integration branch now if any worker in the run is a cloud worker (a cloud worker's base must be on the remote). Otherwise push it after the first land.
3. Set up the run directory ([run-rules](../run-rules.md#run-directory)).

`stacked` and `independent` have no integration branch: skip step 1's branch and worktree.

## spawn

For each frontier ticket, within the cap:

1. `git worktree add <worktree root>/<KEY> -b <ticket branch> <start point>`, where the start point is the integration branch, the blocker's ticket branch (`stacked`) or `origin/<base>` (`independent`, or a `stacked` root).
2. Bootstrap it as the repo's own instructions say. A worktree holds only tracked files: copy `.env`, set any path variables to the worktree root, install dependencies. Never print `.env` values.
3. Start a fresh background subagent with the worktree as its working directory and the kickoff from [../worker-brief.md](../worker-brief.md). Never a fork: a fork carries your transcript. A harness subagent type that makes its own worktree may replace steps 1 and 2, if its worktree starts from the right start point.
4. Adapter lines for the kickoff: `Push: no` for `integration`; `Push: yes, your ticket branch only` for `stacked` and `independent`, because their PRs need the branch on the remote.

For a ticket that checks against another repo's work in progress, add that repo's branch as a read-only detached worktree and name its path and SHA in the kickoff.

## land

For `integration`, in the integration worktree, one ticket at a time:

```bash
git merge --ff-only <ticket branch>
```

If it isn't a fast-forward, resume the same worker to merge the integration tip and resolve ([run-rules](../run-rules.md#landing)). Then mark the ledger row `built`, recompute the frontier, and push the integration branch if it's already on the remote.

For `stacked` and `independent`, land is the worker's push; check the pushed SHA matches its report.

## Liveness

A local background subagent's sign of life is its commits in its worktree and its output. Check both each time you come back to the run, as the worker brief's orchestrator section says.

## cleanup

After the final report:

```bash
git worktree remove <worktree root>/<KEY>   # each ticket worktree, then _integration
git branch -d <ticket branch>               # landed integration-shape ticket branches only
git worktree prune
```

Keep the integration branch, every branch a PR uses, and any ticket branch that didn't land (`failed`). Don't touch `refs/stash`: all worktrees share it.
