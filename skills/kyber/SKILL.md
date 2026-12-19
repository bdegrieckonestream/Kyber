---
name: kyber
description: "Kyber's front door. Routes a task to a playbook, resolves Kyber's config (check-in level, disabled items, model roles, team layers, slots, extension skills), runs the steps, proves the result, and records the run (step timing, usage line, feedback). Use for /kyber, /kyber <task>, /kyber setup, /kyber setup update, /kyber feedback <note>, /kyber retro, or starting any task in a repo that uses Kyber."
metadata:
  kyber-version: "18"
  origin: kyber
---

# Kyber

`/kyber setup` and `/kyber setup update` (or `/kyber update`) follow `<kyber>/references/setup.md`: read it first. `/kyber feedback <note>` runs **Feedback** below. `/kyber retro` is a task routed straight to the `retro` playbook, `<kyber>/playbooks/retro/PLAYBOOK.md`. Anything else is a task: run **Run**.

This file's folder is `<kyber>`: put its absolute path wherever this file says `<kyber>`. The plugin root, written `<root>` below, is `<kyber>/../..`; when `<kyber>/.plugin-root` exists (the skills were copied into `~/.cursor/skills` by `scripts/install-skills`, with no plugin), `<root>` is the folder that file names, a full clone of Kyber. On a Cursor Cloud Agent VM, where Settings > Skills > Sync copied the skills, that file names a folder on the person's own machine. Run `python3 <kyber>/scripts/kyber_config.py where` first and read `<root>` from its JSON: it uses a Kyber checkout in the workspace, else `~/.kyber/kyber`, else clones https://github.com/bdegrieckonestream/Kyber.git there, with no action from the user. If it can't (no git or no network), show its message and stop. Every script does the same lookup itself. On a cloud VM `where` also fast-forwards a clean Kyber checkout on its default branch, because the environment's snapshot holds the Kyber of when it was built; when its `refresh` says `updated`, read this file again before going on, and use `toVersion` as the run's Kyber version.

## Run

1. **Resolve config.** List the model slugs your `Task` tool accepts (its `model` parameter) into a temp file, one per line, then run `python3 <kyber>/scripts/kyber_config.py resolve --available <file>`. Leave out `--available` only when you can't list them. Exit 2 means the merged config (`config/defaults.json`, the team layers' config, and `~/.kyber/config.json`) is invalid: show the error, point to `/kyber setup`, and stop. Otherwise keep the printed block; it is the **run block**, and it holds the check-in level, disabled items, settings, records folder, team layers, resolved model roles, slots and extensions for this run. Show its `# warning` lines to the user once. On a cloud VM the person's config reaches the run through the repo's `.kyber/config.json` or their config repo, not `~/.kyber`. When the block has the warning `no Kyber config found on this cloud VM`, tell the user that once and run **Cloud Agent VMs** in `<kyber>/references/setup.md` now: ask the setup questions, write the answers to the repo's `.kyber/config.json`, then continue with the new run block. Never continue on defaults without saying so, and never stop the run for the lack of a config. A warning like `using inherit-parent` means a configured model isn't available on this VM; the run goes on with the parent model.
2. **Personal router rules.** If the run block's extensions list `kyber`, read that file now. Its rules take precedence over this file.
3. **Load poteto-mode.** Read `<kyber>/../poteto-mode/SKILL.md` in full and follow it. Where it and this file differ, this file wins.
4. **Route.** Kyber's own playbooks come first (see **Playbooks**); when none fits, pick the playbook per poteto-mode's Playbooks section. A bare ticket link ("Do this ticket <URL>") routes on the ticket's type, read through the `ticket-tracker` slot: a bug goes to `fix-bug`, whose defaults need nothing more in the prompt. A prompt with several ticket links or keys ("Triage KEY-1, KEY-2, KEY-3", "Do these tickets <URL> <URL>") is listed with `python3 <kyber>/scripts/kyber_tickets.py parse --task-file <prompt file>`. Its bugs route once to `fix-bug` as a batch (its **Several tickets** section), which starts one run per ticket, and each ticket of another type routes on its own type after the batch. A playbook in the run block's disabled playbooks doesn't exist for routing, and neither does a disabled skill. Never ask the user which playbook or skill to use.
5. **Start the run record** (below) and add its `run: <id>` line to the run block. In a batch, each ticket starts its own run record when its turn comes.
6. **Copy the steps into the todo list**, tagged with checkpoints (below), then run them, timing each one.
7. **Branch.** Before the first edit, fetch the base branch (the run block's `git.baseBranch`, else the repo's default branch) and create the run's branch from it. The name comes from the personal router rules when they set one, else the `branch-naming` slot (see **Slots**).
8. **Finish the run record** after the last step, or when the run stops for good.

### Playbooks

Kyber's playbooks live in `<kyber>/playbooks/<name>/PLAYBOOK.md`. Each one runs on a poteto-mode playbook or skill and replaces its numbered steps:

| Task | Playbook | Runs on |
| --- | --- | --- |
| Something is broken: a bug ticket, an error, a regression | `fix-bug` | poteto-mode Bug fix, `diagnosing-bugs` |
| A small feature or one ticket, shipping as one PR from one repo | `small-feature` | poteto-mode Feature, `tdd` with the RED review gate |
| Review a PR or branch this run didn't write | `review-code` | `code-review` |
| Write or open the PR for finished work | `open-pr` | poteto-mode Opening a PR, `pr` |
| Build a spec's tickets, or ship a queue of separate changes, through workers | `build` | `implement-spec` through its extension, `divergence-review` |
| `/kyber retro`: turn open feedback and run records into proposed changes, the bottleneck report and unused-skill tags | `retro` | run records and feedback in the records folders |

A task that fits one of these goes there, even when a poteto-mode playbook also fits. When one is disabled, route as if it didn't exist; poteto-mode's playbook for the task takes over. Wherever any playbook says to run **Opening a PR**, run `open-pr` instead, unless `open-pr` is disabled. The playbooks reach tickets and UI proof only through the `ticket-tracker` and `ui-proof` slots.

`build` replaces poteto-mode's `autopilot-stack` and `autopilot-full`, which stay disabled; route a queue of separate PRs to `build`, never to them.

### Paths

Vendored playbooks moved from `playbooks/<name>.md` to `playbooks/<name>/PLAYBOOK.md`. Any `playbooks/<name>.md` in vendored text or in Kyber's playbooks, poteto-mode's own Playbooks section included, means `<kyber>/../poteto-mode/playbooks/<name>/PLAYBOOK.md`.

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

**Record every checkpoint**, stopped or not, with `kyber_run.py checkpoint` (see **Run record**). A stop's outcome is `approved` when the user accepted the draft and every recommended answer unchanged, `changed` when they changed anything, and `rejected` when they stopped the run. A checkpoint that didn't stop is `passed`. These outcomes are the evidence the retro uses to loosen check-ins, so don't round `changed` down to `approved`.

**The pr stop asks about the run.** Add one question to the pr form: "Anything to change about how this run went?", with `Nothing to add` (recommended) and `Yes` as options; the user writes their note in the form's free-text answer. A note becomes a Feedback entry (see **Feedback**) with their handle as author, written before the PR opens. At a level where pr doesn't stop, don't ask.

**Evidence before claims.** Append this to every `verify` todo: re-run the checks yourself on the merged branch, never accept a worker's "done", and show one passing test or recorded live check per acceptance criterion, with the command and its result.

**Hard limits, at every check-in level.** Never merge a PR. Never push to `main` or the repo's default branch. Stop at a checkpoint before any write outside the repo (an issue tracker, chat, a wiki, email), even at `none`. This replaces the line in poteto-mode's Autonomy section that lets ticket updates and team chat proceed without asking.

**PRs.** When the run block says `pr.draft: yes`, open every PR as a draft and leave it draft; the user marks it ready. With `pr.draft: no`, open it ready for review unless the repo's rules or the environment say otherwise. PRs target `git.baseBranch`, else the repo's default branch. The run block's `pr.repos` names, per repo, the reviewers, labels and milestone its PR check needs; `open-pr` sets them with `scripts/kyber_pr_meta.py` right after the PR opens. Screenshots and videos go into PR text only as media GitHub shows inline, through `scripts/kyber_pr_media.py` (`open-pr` step 5), never as a `cursor.com` or `/opt/cursor/artifacts` link.

## Skills and extensions

- A skill in the run block's disabled skills is absent. If a step calls one, skip that part of the step and say so.
- The run block's layer skills are skills a layer brings, outside this plugin. Treat each like one of Kyber's own: when a step or the user names it, or the task matches what it's for, read it from its path (or its extension, below). A layer skill that's also installed some other way is the same skill; the run block's path is the one to read.
- When you would load a skill, because a step names it or its trigger matches, and the run block's extensions list it, read the extension's path instead. The extension tells you to use its base skill unchanged and adds rules that take precedence. The run block already picked the winner: personal (`~/.kyber/extensions/`), then each team layer in the order the `layers` config lists them, then Kyber's own (`extensions/base/`), then the base skill alone. Extensions never load on their own.
- Before applying an extension's rules, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, lint config). The repo wins; say so when it does.
- A skill whose `metadata.deprecated` is set still loads and runs as usual; the tag only marks it for review. Record its use like any other, since use is what lifts an unused tag.

## Layers

A **layer** is a folder holding `kyber-layer.json`, outside this plugin. Team layers live in a team's own repo (for example a `kyber/` folder in the team's skill repo); the `layers` list in `~/.kyber/config.json` names them, first listed wins, and an entry may name the layer folder or the repo that holds it in `kyber/`. A layer adds skills (its `skills` list), extensions for Kyber's skills or its own, slot fills, and team defaults for `pr`, `git`, `ticket` and `disabled`; the user's own config wins over every layer. Personal extensions live in `~/.kyber/extensions/<base-skill>/SKILL.md` and win over every layer. The run block lists the layers that loaded; a layer that's missing, invalid, or built for another Kyber version shows as a `# warning` and is skipped, never stopping the run.

## Slots

A **slot** is a capability a step needs that varies by team or person. Playbooks and steps never name a team's skill for it; they use the slot. The run block says how each slot is filled for this run: by the user's `slots` config, else by the first layer that fills it, else by the base fallback below. A fill can name a skill to load (read the path, or the installed skill by name), a `when` saying where it applies, a ticket key `pattern`, and a `rule` in plain words; follow all it gives.

| Slot | Used when a step | Base fallback |
| --- | --- | --- |
| `ui-proof` | proves a change a person sees in a browser | The repo's `verify-*` skill if it has one, else a recorded live check (Playwright or screenshots) of the changed screen. Before a Playwright capture, run `<kyber>/scripts/ensure_playwright.sh --dir <repo>` (`.ps1 -Dir` on Windows): it uses the repo's pinned version and installs Playwright or Chromium when missing; on `Not ready`, report its reason and leave the proof undone, never skipped silently. Capture only once the UI has settled (open menus and dialogs fully visible, no animation running; turn animations off where the driver allows), on readable seed data, and look at each image before it goes into a PR. Outside the fill's `when`, use the fallback |
| `ticket-tracker` | reads a ticket into the work brief, or links one | The task text; a GitHub issue through `gh issue view`. A reference that matches the fill's `pattern` goes through the fill |
| `ticket-batch` | publishes an approved breakdown as linked tickets | Stop after the approved breakdown and write the graph file locally; never create tickets one by one |
| `docs-layout` | writes a grill, spec, ADR or ticket graph file | The repo's own convention, else `docs/specs/` for specs and graph files and `docs/adr/` for ADRs |
| `branch-naming` | creates a branch | The environment's rule (cloud agents name a required prefix), else `<type>/<short-slug>` |

When a filled slot's skill can't be found, say so once and use the fallback.

## Models and subagents

- The run block's role lines replace `~/.cursor/rules/pstack-models.mdc`. Wherever poteto-mode or a skill (`arena`, `swarm`, `interrogate`) says to read a role's line from that file, read it from the run block. Kyber has no `/setup-pstack`; never suggest it.
- Kyber ships no `poteto-agent`. Where poteto-mode says `subagent_type: "poteto-agent"`, spawn `generalPurpose` with the role's model from the run block, and omit `model` for `inherit-parent` or `auto`. Routed skills that set their own `subagent_type` keep it.
- A role in the config is a slug or `{"prefer": [slug, ...]}`: the first slug this session can run is used, and when none can, the run block says `inherit-parent` with a `# warning` line. Show it once; a missing model never stops a run. Cloud models differ from local ones, so `/kyber setup` offers fallbacks (ending in `auto`).
- The first line of every kickoff is `Read <kyber>/worker.md before anything else.`, with `<kyber>` written out as an absolute path. It replaces poteto-mode's `worker.md` line. Then paste the run block (with its `run:` line), then the goal and the task.

## Run record

`<kyber>/scripts/kyber_run.py` keeps the run record in `~/.kyber/runs/<id>.json` (or `$KYBER_HOME/runs/`). Its usage line goes to `usage/YYYY-MM.md` and feedback entries to `feedback/`, under the run block's `records` folder (`~/.kyber/records/` unless the user set `records`). Pass `--records <that folder>` before the command on every call (`kyber_run.py --records <folder> start ...`). Nothing is committed or pushed. Every command below takes `--run <id>` except `start`.

- **Start**, right after routing: `python3 <kyber>/scripts/kyber_run.py start --where local|cloud --repo <repo folder name> --playbook <name> --checkins <level> --task "<goal in one line>"`. It prints the run id.
- **Steps.** `step start <n> "<todo text>" --checkpoint <tag>` when a todo starts, `step end <n> [--status failed|skipped]` when it ends. Starting a step again counts a retry. Don't spend a separate shell call on timing: chain it onto the step's first or last real command (`python3 ... step start 3 "..." && <command>`), or onto the next step's.
- **Skills.** `use <name> [<name> ...]` for each skill the run loads, and `<owner>/<base>` for an extension loaded in its place. Chain it like the step calls.
- **Checkpoints.** `checkpoint <tag> --outcome approved|changed|rejected|passed [--note "<what the user changed>"]`.
- **Finish.** `finish --outcome pr|done|stopped|abandoned [--pr <url>]`. It closes open steps as `unfinished`, appends the usage line, and prints the run record as Markdown with its path, with the run's feedback entries embedded. Attach that file's contents, unedited and in full, to the run's PR (in the body's notes or a comment) and tell the user where the usage line and any feedback entries were written. On a cloud agent this is required: the VM's records vanish with it, and the retro collects the usage line and feedback entries from the PR.

If a `kyber_run.py` call fails, say so once in your reply and keep working; a broken record never stops a run.

## Feedback

A Feedback entry is one observation about a run, from the user or from an agent; `<root>/feedback/README.md` defines the format, the categories and the catch stages.

**`/kyber feedback <note>`** records the user's note at any time, in or out of a run. Read `<kyber>/references/feedback.md` and follow it.

**Agent self-reports.** Write an entry yourself, with `--author agent`, when your own judgment says a step or setup took unusually long for what it was, a step retried or failed repeatedly, or you waited on infrastructure outside Kyber (a sim, an install, a laptop, a tracker's rate limit). There are no time limits; some work legitimately takes hours, so judge against what the step should have cost. Use `bottleneck` for infrastructure outside Kyber and `slow` for Kyber's own process. Take the cost from the run record's step times rather than guessing, write `unmeasured` when you have no number, and mark the cause `suspected` until it's tested. Fold repeats into the existing entry (step 3 in `<kyber>/references/feedback.md`). Self-reports never stop the run, never trigger a checkpoint, and never ask the user anything; mention them once in your final reply.
