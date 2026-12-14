# Independent verify

Part of Kyber's build playbook ([SKILL.md](SKILL.md)). It runs after the review and fix pass, before any PR opens. `code-review` reads the code; this step proves it works, run by agents that wrote none of it, because the agent that wrote a change is the one that wants it to be green.

## Who verifies

- Fresh verifiers that wrote none of the run's code: not an implementer, not the fix-pass worker. Fan them out per the `swarm` skill, one verifier per lane below, on the run block's `swarm workers` model.
- Each brief names the head SHA to verify, the PR's tickets, the spec, and the report path. Nothing else: no summary of what changed or what to look for.
- You (the orchestrator) own the verdict, and you audit it: a lane result that doesn't name its SHA and the commands it ran gets dropped and its verifier respawned once. A second miss is a gap, and a gap is never a pass.

## What gets verified

One verify per PR the shape will open: each repo's integration head for `integration`, each ticket head for `stacked` and `independent`.

## Lanes

| Lane | Proves | Passes when |
| --- | --- | --- |
| Gates | The repo's own checks hold at the head | Tests, lint, type checks and build for the touched paths, run fresh at the head SHA, with zero failures in the output. A summary or a worker's report doesn't count |
| Criteria | Every acceptance criterion holds | Each acceptance criterion of the PR's tickets maps to one passing test or one recorded live check at the head, with its command and result. A criterion with nothing mapped fails the lane |
| Live | The load-bearing behavior works on the real surface | Driven through its real entry point (below), with the command, clip or output recorded |
| Diff audit | The diff is what the tickets asked for, and nothing loosened a gate | No work outside the tickets, no weakened or deleted assertions, no new skip markers, no check disabled or set to soft-fail. A disabled or soft-failed check always comes back out |

**The live lane's driver,** picked by what the PR changes:

1. The repo's own `verify-*` skill, when it has one.
2. A change a person sees in a browser: the `ui-proof` slot, as the run block fills it, within its fill's `when`. Follow the fill's `rule`. When the fill must run against an open PR, or its rule says to ask first, record the lane as `live lane open: ui-proof at the pr step`; the PR step asks or runs it, and its result replaces that line.
3. Otherwise, the real entry point itself: the CLI, the endpoint, the job, or a short script that calls the public interface, with its command and output recorded. Calling internals doesn't count.

A backend change that needs the local Docker stack runs its live lane through the local-worktree adapter; on a cloud VM without one, the lane is `inconclusive`, not passed.

## Verdict

| Verdict | When |
| --- | --- |
| `verified` | Every lane passed, with evidence at the head SHA |
| `verified, live lane open (<reason>)` | Gates, criteria and diff audit passed; the live lane waits on the `ui-proof` fill at the PR step or has no driver. The PR says so in its Evidence |
| `issues` | A lane shows a problem with a failing run at the head, or a doc line the PR made wrong |
| `inconclusive` | A lane couldn't run or came back without evidence. Never a pass |

**Block only for what you can show.** A problem blocks only with a failing run at the head or a doc line the PR made wrong. A problem the base already has (the base branch, or the PR below in a stack) doesn't block unless the PR copies it or newly reaches it. Everything else is a follow-up in the PR and the final report.

## Fixing what verify found

1. One fresh implementer, with [worker-brief.md](worker-brief.md), fixes the shown problems on the PR's branch, landing through the shape's rules.
2. One verifier, not a full fan-out, re-runs the gates and the failed lanes at the new head.
3. That's the only fix round. What still fails goes in the PR as not verified and in the final report's waiting-on-you list.

## Later heads

A verdict covers one patch at one head.

- A rebase, a conflict resolution, a restack or a minor fix gets one verifier at the new head. A wording-only change gets none. New behavior, a redesign or a large new diff gets a full verify again.
- When the PR's diff against its base has the same `git patch-id` as the one verified, the verdict carries over. Log the carry-over in the trail with both SHAs.

## Report

Write `verify-<repo>.md` (or `verify-<repo>-<ticket>.md` for per-ticket shapes) in the run directory:

```markdown
# Verify: <repo> <PR head branch>

**Head:** <SHA>   **Base:** <SHA>   **Verdict:** <verdict>

| Lane | Verifier | Result | Evidence |
| --- | --- | --- | --- |
| Gates | <agent id> | pass | `<command>` → <n> passed, 0 failed |

| Criterion | Ticket | Check | Result |
| --- | --- | --- | --- |
| AC-1 | PROJ-101 | `<command or live check>` | pass |

**Follow-ups:** <non-blocking findings, or "none">
```

Log the verdict in the trail with the report path and the head SHA.
