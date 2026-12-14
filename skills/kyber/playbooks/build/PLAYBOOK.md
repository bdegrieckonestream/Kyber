---
name: build
description: "Use to build a spec's tickets, or to ship a queue of separate changes, through fresh workers in local worktrees or Cursor Cloud: plan the run, a divergence review before any code, build the frontier, one review and fix pass, independent verify, then draft PRs in an integration, stacked or independent shape."
metadata:
  kyber-version: "1"
  origin: kyber
---

### Build

Kyber's one build playbook (ADR-0005). It runs Matt's `implement-spec` skill through the extension the run block resolves for it: Kyber's own is `extensions/base/implement-spec/SKILL.md`, and a team layer's or personal one builds on it. Read that extension and the files it lists before step 2: its rules, the run rules, the worker brief, the verify step and the adapters hold. The steps below replace `implement-spec`'s numbered steps; each names the upstream step it carries out.

One spec's tickets with blocking edges, or a queue of separate changes (a ticket set with no edges), runs here. One ticket in one repo with no spec is `small-feature`'s job.

1. [checkpoint: requirements] **Requirements.** Name the spec, the ticket set and the code repos. Out of scope: anything no ticket asks for.
2. [checkpoint: spec] **Plan the run** (upstream step 1). Read the spec, the graph file and every ticket. Start the run directory, the ledger and the decision trail. Write the plan: the frontier, skipped tickets with reasons, the PR shape per repo with the reason it was picked, the adapter per ticket, and the integration branch names. At a stop, the plan is the draft and the PR shape is a question with the picked shape as the recommended answer.
3. [checkpoint: verify] **Divergence review.** A fresh subagent on the `divergence-review` skill in `tickets` mode, given only the spec path, the graph file path (or the ticket keys) and `<run directory>/divergence.md`. At most two rounds; act on the verdict as the extension's **Divergence verdict** says.
4. [checkpoint: design] **Explore** (upstream step 2, optional). Exploration notes go in the run directory.
5. [checkpoint: build] **Prepare** (upstream step 3, minus its PR line). Per code repo, the adapter's **prepare**.
6. [checkpoint: build] **Build the frontier** (upstream steps 4 to 6). One implementer per frontier ticket from the worker brief, within the adapter caps. Land each finished ticket as the run rules say for its repo's PR shape, update the ledger, spawn the next frontier tickets, and watch every worker's liveness.
7. [checkpoint: verify] **Review and fix** (upstream step 7). One `code-review` per PR the shape will open, one fix pass by one fresh implementer, then the checks that cover the fixes. No second review.
8. [checkpoint: verify] **Independent verify.** The extension's `verify.md` on every PR head.
9. [checkpoint: pr] **Open the PRs** (upstream step 8, replaced). For each PR the shape calls for, run `open-pr`'s steps with the heads, bases and body rules in the run rules. The pr stop is one form for all of the run's PRs.
10. [checkpoint: pr] **Report and clean up** (upstream step 9). The final report, each adapter's **cleanup**, and the decision trail's audit.

**Reply:** the final report from the run rules, waiting-on-you first, ending with the decision trail's Attention section.
