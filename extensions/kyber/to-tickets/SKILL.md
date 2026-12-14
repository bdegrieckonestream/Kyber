---
name: to-tickets
description: "Kyber team extension of the to-tickets skill: approved slices are published to Jira through the Jira batch add-on, with native Blocks links, a Ready for agent line instead of a triage label, and a tickets graph file next to the spec. The router loads it in place of to-tickets; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: to-tickets
---

Use the `to-tickets` skill ([skills/to-tickets/SKILL.md](../../../skills/to-tickets/SKILL.md)) unchanged: gather context, draft tracer-bullet slices with their blocking edges, and iterate with the user until the breakdown is approved. Then apply the rules below. Where they differ from `to-tickets`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, a `docs/agents/issue-tracker.md`); where the repo says otherwise, the repo wins, and say so.

## The tracker

Tickets are Jira issues, created through onestream-developer's `core-jira-ticket` skill (the Jira operating model). Specs are repo files under `docs/worklog/`, never tickets (see the Kyber team extension of `to-spec`). `to-tickets` needs no `/setup-matt-pocock-skills` configuration: skip that line.

When `to-tickets` fetches a reference in step 1, a Jira key (such as `AIENG-12345`) or browse URL is read through `core-jira-ticket`, and a spec is read from its file path.

## Publishing (replaces step 5)

Hand the approved slices to the **Jira batch add-on** (`jira-batch-publish`), which defers to `core-jira-ticket` for fields, routing and guardrails. It asks the shared questions once for the batch, shows one preview with the blocking edges, creates the tickets in dependency order, adds the Blocks links, and saves the graph file. Pass it, per slice: number, title, what it delivers, acceptance criteria, blocked by (slice numbers), the code repo it changes if known, and the spec path.

If `jira-batch-publish` isn't installed, stop after the approved breakdown. Leave the slice list in the conversation, say that publishing waits on the batch add-on, and don't create tickets one by one or fall back to local files.

These tracker rules replace the matching parts of step 5:

- **Parent:** the epic a person chooses from the add-on's list of open epics. Never the spec, never a new epic, never a sub-task: skip "make each ticket its sub-issue".
- **Spec link:** each ticket's Context says `Spec: <repo>, <path of the spec file>, <branch or commit>`. The spec must be committed and pushed first.
- **Blocking:** native Jira **Blocks** links, created after the tickets. No "Blocked by" section in the body.
- **Labels:** only `agent-created`. Instead of the `ready-for-agent` label, the last line of each ticket's `## Decisions` is `Ready for agent: yes` or `Ready for agent: no (reason)`. A slice is `yes` only when every acceptance criterion is checkable by a command or test and no human decision is pending.
- **Acceptance criteria:** the `- [ ]` list becomes the Acceptance Criteria table in the Jira template, with how each one is checked.
- **Graph file:** `XXXX-tickets.json` next to the spec in `designs/` (same `XXXX` as the spec file), holding each ticket's key, repo, `Ready for agent` and blocking edges. The build playbook reads it as its task graph. Commit and push it with the spec.
- **Status:** never changed by an agent. People move tickets.
