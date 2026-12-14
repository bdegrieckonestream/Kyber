---
name: code-review
description: "Kyber extension of the code-review skill: the fixed point defaults to the merge base with the PR's base branch, the spec comes from the ticket-tracker slot or a spec file in the docs-layout slot's place, and every finding carries evidence. The router loads it in place of code-review; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: code-review
---

Use the `code-review` skill ([skills/code-review/SKILL.md](../../../skills/code-review/SKILL.md)) unchanged: the two axes, the smell baseline, the parallel fresh-context sub-agents, and the aggregation without reranking. Then apply the rules below. Where they differ from `code-review`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, `CONTRIBUTING.md`); where the repo says otherwise, the repo wins, and say so.

## The fixed point (replaces "ask for it")

When no fixed point was given, use the merge base with the base branch: the PR's base (`gh pr view <n> --json baseRefName`) for a PR, else the run block's `git.baseBranch`, else the repo's default branch. Fetch that branch first, and name the fixed point and its SHA in the report.

## The tracker (replaces the `/setup-matt-pocock-skills` line)

The tracker is the run block's `ticket-tracker` slot. Skip the `/setup-matt-pocock-skills` line. Look for the spec in this order:

1. A ticket reference in the PR title, body, branch name or commit messages: one matching the slot fill's `pattern`, or a GitHub issue reference (`#123`, `Closes #45`). Read it through the `ticket-tracker` slot and use its acceptance criteria as the spec.
2. A path the request names.
3. A spec file matching the branch or feature, where the `docs-layout` slot puts specs, with its ticket graph file if there is one.

With none of these, skip the Spec sub-agent and report "no spec available". Don't ask where the spec is.

## Evidence (adds to both briefs)

Add to both sub-agent briefs: "Every finding quotes the hunk it is about, with file and line. A claim that something breaks, fails or regresses also names the command or repro that shows it; without one, report it as a question, not a finding."

## Reporting

Number the findings across both axes (`Issue 1`, `Issue 2`, ...) so they can be referred to, while keeping them under their own axis headings. Drop any finding that would make no material difference. Mark each `blocking` or `non-blocking`; a documented-standard breach or a spec miss can be blocking, a baseline smell never is.
