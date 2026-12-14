# Worker brief

Part of Kyber's build playbook ([SKILL.md](SKILL.md)). Every implementer, including the fix-pass implementer, starts from this kickoff. The same in both adapters; the adapter adds only its own lines (push or not, where the worktree is).

## Kickoff

Pointers only. Don't paste what a pointer already holds.

```text
Read <kyber>/worker.md before anything else.
<run block, with its run: line>

Ticket: <KEY> (read it through the run block's ticket-tracker slot; if you can't read it, stop and report)
Spec: <spec repo>, <path>, <ref>
Repo: <repo>   Path: <worktree or clone path>   Branch: <ticket branch>   Base: origin/<branch it lands on>
Notes: <run directory>/ (read before exploring)
Check against: <backend repo>, origin/<branch>, <SHA>   (only for a ticket that depends on another repo)
Build: with the tdd skill, as the run block resolves it. Honor the repo's glossary and ADRs.
Never write to the tracker. Never open a PR. Never push to the base, the integration branch or a branch you didn't create.
Guards: follow "Before you act", "Sign of life" and "Before you report" in <kyber extensions>/base/implement-spec/worker-brief.md.
```

`<kyber>` is the absolute path of `skills/kyber/`, and `<kyber extensions>` the absolute path of the plugin's `extensions/` folder.

## Before you act

Stale state fails silently, so check it before the first edit and again before you report:

1. **Fetch, and retry a failed fetch.** `git fetch origin <base>`. On failure, retry twice more, waiting a little longer each time. If it still fails, stop and report `blocked: fetch failed`, because working on an old base is worse than not working.
2. **Path.** The working directory is the path in your kickoff. If it isn't, stop and report.
3. **Branch.** `git branch --show-current` is the ticket branch in your kickoff. If it isn't, stop and report.
4. **Base.** `git merge-base --is-ancestor origin/<base> HEAD` passes. If not, and the branch has no commits of yours, reset onto `origin/<base>`; if it has, merge `origin/<base>` in.
5. Write down `git rev-parse origin/<base>`: it's the base SHA your result reports.

## Sign of life

The orchestrator judges you by side effects, not by status text. Commit after each green `tdd` cycle; a cloud worker pushes each commit, because unpushed work dies with the VM. A long step with no commit (a slow install, a full test run) gets one short status message when it starts. Going quiet past the orchestrator's stuck-after time counts as failure, and the orchestrator may replace you from your last pushed commit.

## Before you report

1. Merge the tip of `origin/<base>` into your branch, then repeat "Before you act" steps 1 to 4.
2. Run the ticket's checks on that final commit: one passing test or recorded check per acceptance criterion, plus the repo's lint and type checks for the touched paths.
3. Commit, and push if your adapter says so.
4. Report, with nothing summarized away:

```text
Ticket: <KEY>   Branch: <branch>   Path: <path>
Commit: <SHA>   Base SHA: <origin/<base> SHA you merged>
Checked against: <backend SHA, or n/a>
Checks: <command> → <result>, one line per acceptance criterion, then lint and types
Not verified: <anything you couldn't check, and why, or "nothing">
Feedback entries: <files you wrote, or "none">
```

A worker that can't finish stops and reports what blocked it, with the same fields filled as far as they go.

## For the orchestrator

- **Stuck-after.** When you spawn a worker, write its id, adapter and a stuck-after time in the ledger. Base the time on past workers of the same kind in this run or earlier trails; with none, judge it from the ticket's size and say it's a guess. There's no fixed limit.
- **Probe on schedule.** Each time you come back to the run (a worker finishes, a land, a timed check), look at every running worker's last sign of life: its last commit or push, its last message. Update the ledger's last-sign-of-life column.
- **Silence is failure.** A worker past its stuck-after with no new sign of life, one that errors, or one that can't start a turn is stuck. Resume it once. If it's still silent, replace it with a fresh worker from its last pushed commit, with the old branch as an extra pointer ("continue from its commits"), and log both in the trail. A worker waiting on a question isn't stuck: answer it.
- **Check the result against the repo.** Before landing, confirm the reported commit exists on the reported branch and that its base SHA is the current tip of the branch it lands on, or an ancestor the land can still fast-forward over. A report that doesn't match the repo is not done; resume the worker.
