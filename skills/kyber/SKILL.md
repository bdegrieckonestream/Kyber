---
name: kyber
description: "Kyber's front door. Routes a task to a playbook, resolves Kyber's config (check-in level, disabled items, model roles, extension skills), runs the steps and proves the result. Use for /kyber, /kyber <task>, /kyber setup, or starting any task in a repo that uses Kyber."
metadata:
  kyber-version: "1"
  origin: kyber
---

# Kyber

`/kyber setup` runs **Setup** below. `/kyber feedback` is not built yet (phase 4); say so and stop. Anything else is a task: run **Run**.

This file's folder is `<kyber>`: put its absolute path wherever this file says `<kyber>`. The plugin root is `<kyber>/../..`.

## Run

1. **Resolve config.** List the model slugs your `Task` tool accepts (its `model` parameter) into a temp file, one per line, then run `python3 <kyber>/scripts/kyber_config.py resolve --available <file>`. Leave out `--available` only when you can't list them. Exit 2 means the merged config (`config/defaults.json` plus `~/.kyber/config.json`) is invalid: show the error, point to `/kyber setup`, and stop. Otherwise keep the printed block; it is the **run block**, and it holds the check-in level, disabled items, resolved model roles and extensions for this run. Show its `# warning` lines to Ben once.
2. **Personal router rules.** If the run block's extensions list `kyber`, read that file now. Its rules take precedence over this file.
3. **Load poteto-mode.** Read `<kyber>/../poteto-mode/SKILL.md` in full and follow it. Where it and this file differ, this file wins.
4. **Route.** Pick the playbook per poteto-mode's Playbooks section. A playbook in the run block's disabled playbooks doesn't exist for routing, and neither does a disabled skill. Never ask Ben which playbook or skill to use.
5. **Copy the steps into the todo list**, tagged with checkpoints (below), then run them.
6. **Branch.** Before the first edit, fetch the base branch and create the run's branch from it. The branch name comes from the personal router rules when they set one; otherwise follow the environment's rule (cloud agents name a required prefix).

### Paths

Vendored playbooks moved from `playbooks/<name>.md` to `playbooks/<name>/PLAYBOOK.md`. Any `playbooks/<name>.md` in vendored text, poteto-mode's own Playbooks section included, means `<kyber>/../poteto-mode/playbooks/<name>/PLAYBOOK.md`.

## Checkpoints

The tags are `[checkpoint: requirements|design|spec|build|verify|pr]`. When you copy a playbook's steps, keep any tag it carries. Untagged vendored steps get one by what they do:

| Tag | Step |
| --- | --- |
| `requirements` | Added as the first todo of every run: the restated goal, acceptance criteria, and what's out of scope |
| `design` | Tracing a shape, `architect`, picking an approach |
| `spec` | Writing a plan, spec, or ticket breakdown |
| `build` | Delegating or writing the change |
| `verify` | Any step that verifies, tests, measures, or proves |
| `pr` | Opening a PR, or shipping |

A run stops at a checkpoint only when the run block's `stops` names it (`heavy` stops at all six, `moderate` at requirements, spec and pr, `none` at none). At a checkpoint that doesn't stop, put its summary in your reply and keep going.

**A stop is one batched form.** Show the draft (requirements, spec, or the diff summary), then one AskQuestion form with every open question, each with the recommended answer first. Apply recommended defaults that don't change the requirements, and list what you applied. Never stop twice for one checkpoint.

**Evidence before claims.** Append this to every `verify` todo: re-run the checks yourself on the merged branch, never accept a worker's "done", and show one passing test or recorded live check per acceptance criterion, with the command and its result.

**Hard limits, at every check-in level.** Never merge a PR. Never push to `main` or the repo's default branch. Stop at a checkpoint before any write outside the repo (Jira, Teams, Confluence, email), even at `none`. This replaces the line in poteto-mode's Autonomy section that lets ticket updates and team chat proceed without asking.

## Skills and extensions

- A skill in the run block's disabled skills is absent. If a step calls one, skip that part of the step and say so.
- When you would load a skill, because a step names it or its trigger matches, and the run block's extensions list it, read the extension's path instead. The extension tells you to use its base skill unchanged and adds rules that take precedence. The run block already picked the winner: personal, then team (`extensions/kyber/`), then the base skill alone. Extensions never load on their own.
- Before applying an extension's rules, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, lint config). The repo wins; say so when it does.

## Models and subagents

- The run block's role lines replace `~/.cursor/rules/pstack-models.mdc`. Wherever poteto-mode or a skill (`arena`, `swarm`, `interrogate`) says to read a role's line from that file, read it from the run block. Kyber has no `/setup-pstack`; never suggest it.
- Kyber ships no `poteto-agent`. Where poteto-mode says `subagent_type: "poteto-agent"`, spawn `generalPurpose` with the role's model from the run block, and omit `model` for `inherit-parent` or `auto`. Routed skills that set their own `subagent_type` keep it.
- The first line of every kickoff is `Read <kyber>/worker.md before anything else.`, with `<kyber>` written out as an absolute path. It replaces poteto-mode's `worker.md` line. Then paste the run block, then the goal and the task.

## Setup

`/kyber setup` writes `~/.kyber/config.json`. It holds only the keys that differ from `config/defaults.json`, and the router reads it at the start of every run, so nothing else needs regenerating.

1. **Detect models.** List the slugs your `Task` tool's `model` parameter accepts into a temp file. If you can't list any, ask Ben to paste the slugs he has. Never write a slug you haven't confirmed. `inherit-parent` and `auto` are always valid.
2. **Validate what's there.** Run `python3 <kyber>/scripts/kyber_config.py resolve --available <file> --format json`. Exit 2 means `~/.kyber/config.json` breaks the schema: show the errors, and fix or remove those keys with Ben's answer in the form below. Note the current `checkins`, `budget` and `handle`, and every `is not an available model` warning.
3. **Ask once.** One AskQuestion form:
   - Check-in level: `moderate — stop at requirements, spec and PR` (recommended), `heavy — stop at every checkpoint`, `none — never stop, hard limits still apply`. Mark the current one.
   - Budget: `large — xhigh reasoning`, `medium — high reasoning`, `small — medium reasoning`. Mark the current one; `large` matches the defaults.
   - Handle, for personal extensions in `extensions/<handle>/`: offer the GitHub login (`gh api user --jq .login`) and the local part of `git config user.email`, lowercased, plus `none`.
   - One question per role that step 2 flagged, offering the detected slugs at `xhigh` or below, `inherit-parent`, and `auto`. A panel role (a list) takes several.
4. **Write.** Run `python3 <kyber>/scripts/kyber_config.py setup --checkins <level> --budget <size> --handle <handle|none> --available <file>`, plus `--role '<role>=<slug>[,<slug>...]'` per role answer. Exit 1 lists roles that still have no available model after the budget is applied; ask those in one more form and rerun with `--role`. Nothing is written until every role resolves.
5. **Report** the file written, its contents, and the resolved run block.

Setup doesn't migrate old pstack settings, write Cursor rules, or offer to generate verification skills.
