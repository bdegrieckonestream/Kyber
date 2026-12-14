---
name: implement-spec
description: "Kyber's extension of the implement-spec skill behind the build playbook: builds a spec's ticket set (or a queue of independent changes) through local-worktree or cloud workers, with a divergence review before any code, an independent verify step after the fix pass, a decision trail next to the ledger, and a PR shape of integration, stacked or independent PRs. The router loads it in place of implement-spec; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: implement-spec
---

Use the `implement-spec` skill ([skills/implement-spec/SKILL.md](../../../skills/implement-spec/SKILL.md)) unchanged: a fresh implementer per ticket, a frontier that grows as blockers land, one integration branch, `tdd` inside every ticket, `code-review` and one fix pass at the end. Then apply the rules below and in the files next to this one. Where they differ from `implement-spec`, these rules take precedence. Before applying them, check each code repo's own rules (`AGENTS.md`, `.cursor/rules`, any worktree or isolation instructions); where a repo says otherwise, the repo wins, and say so.

These are the rules of Kyber's one build playbook (ADR-0005). It takes one input, a ticket set, and ships it in one of three PR shapes, through two adapters, with the same verify step everywhere.

| File | Holds |
| --- | --- |
| [run-rules.md](run-rules.md) | The workspace, graph, ledger, frontier, concurrency, run directory, landing, PR shapes, the tracker and the final report |
| [worker-brief.md](worker-brief.md) | The implementer kickoff, with its liveness and stale-state guards |
| [verify.md](verify.md) | The independent verify step |
| [adapters/local-worktree.md](adapters/local-worktree.md), [adapters/cursor-cloud.md](adapters/cursor-cloud.md) | How to **prepare**, **spawn**, **land** and **clean up** on this machine or in Cursor Cloud |

The first `implement-spec` extension found is the only one loaded, so a layer's or personal extension that adds to these rules must say to read this file first.

Read `run-rules.md` before the playbook's step 2. Read an adapter before its first spawn, and pick the adapter per spawn as `run-rules.md` says.

## What it builds

- **A spec's tickets.** A spec from `to-spec`, its tickets from `to-tickets`, and the ticket graph file the `ticket-batch` slot writes (or its fallback's local graph file), where the `docs-layout` slot puts it.
- **A queue of independent changes.** A queue is a ticket set with no blocking edges: each item is a ticket, or a one-paragraph item with acceptance criteria the requirements step writes down. It ships in the `independent` PR shape. This covers what pstack's `autopilot-stack` did, which Kyber keeps disabled.

Tickets are read through the `ticket-tracker` slot, as the run block fills it. Skip `implement-spec`'s `/setup-matt-pocock-skills` line.

## Steps

The build playbook, `skills/kyber/playbooks/build/PLAYBOOK.md`, holds the steps; they replace `implement-spec`'s numbered steps. When `implement-spec` loads outside that playbook, run the playbook's steps anyway. "Step N" below means the playbook's step N.

## Where these rules replace upstream lines

- **No PR before the pr step.** `implement-spec` opens a draft PR after the first merge. Here every PR opens at step 9, after verify, so the `pr` checkpoint comes before any PR exists.
- **The orchestrator lands.** There is no merger subagent: the orchestrator is the only writer of an integration branch and lands one ticket at a time.
- **`pr.draft` decides draft or ready.** With `pr.draft: yes`, open every PR as a draft and never mark it ready, which overrides upstream step 8; the final report gives the merge order. With `pr.draft: no`, open PRs ready for review unless the repo's rules say otherwise.
- **The tracker is read-only.** Never resolve, transition, comment on or link a ticket during a build run. Upstream's "resolve each ticket the way the issue tracker closes work" becomes the final report's "what a person should move in the tracker".
- **Hard limits** from the router hold at every check-in level: never merge, never push to the base branch, `main` or a branch the run didn't create.

## Divergence verdict

The review runs before any code, because a requirement lost in the tickets is cheapest to catch here.

- **PASS.** Log it in the trail and go on.
- **PASS WITH DECISIONS.** Apply each recommended option that doesn't change requirements, log each in the trail, and list them in your reply. A decision that changes requirements (drops or narrows a criterion, adds scope) stops the run at the next stop the check-in level allows; if none is left before the PR, hold the affected tickets as `skipped` and say so in the PR and the final report.
- **RETURN.** Fix what the run owns: the graph file, the plan, the ledger's ticket-to-criterion mapping. Then start a new fresh reviewer for round 2. A blocker that needs a ticket or spec edit outside the repo is a write outside the repo, so it waits for a checkpoint; until then its tickets are held as `skipped` with the blocker as the reason.
- **After round 2,** never review again. If blockers remain on tickets that everything else depends on, stop the run and report; otherwise hold those tickets and build the rest.

## Decision trail

Keep the run's decisions in `trail.tsv` next to `ledger.md` in the run directory, per the `show-me-your-work` skill, which owns the format. The ledger says where each ticket stands; the trail says why the run did what it did, so a person who stepped away can trust or undo it.

Log a row for each of these, with a pointer as evidence (SHA, ledger row, report path, PR, agent id):

- the PR shape picked per repo, and why;
- each ticket skipped or held, and why;
- the adapter picked per spawn, and why;
- each divergence round's verdict and what was done about every finding;
- each land, with the SHA, and each non-fast-forward handed back to its worker;
- each worker resumed or replaced, and the side effect (or silence) that triggered it;
- each verify verdict, with the head SHA it covers, and each verdict carried over by patch id;
- each fix pass, and what it fixed.

Before the final report, run `show-me-your-work`'s audit and cross-model review, and end the final reply with its Attention section. Commit the trail only with the repo notes fallback in `run-rules.md`; in the Project store it stays out of git.

## PR shapes

Pick one shape per repo from the graph, never by asking which to use. The plan step shows the pick, and a person can change it at the spec stop.

| Shape | PRs | Picked when |
| --- | --- | --- |
| `integration` | One PR per repo, from the integration branch to the base branch | Default for tickets with blocking edges |
| `stacked` | One PR per ticket, each based on its blocker's branch, the root on the base branch | The task, the repo's rules or a personal extension ask for per-ticket review, and every ticket in the repo has at most one blocker in that repo |
| `independent` | One PR per ticket, each based on the base branch | The repo's tickets have no blocking edges between them |

`run-rules.md` says how each shape lands, restacks and opens its PRs. Ready PRs, and workers force-pushing or babysitting their own PRs, stay out of Kyber.

## Run record

Start the run with `--playbook implement-spec`. Record `implement-spec`, the extension as the run block names it, `divergence-review`, `tdd`, `code-review` and every other skill the run loads with `kyber_run.py use`. Each worker is timed as part of its step; the ledger keeps per-ticket start and end times.
