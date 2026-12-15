---
name: kyber-help
description: "Kyber's help desk: says what to do next from the repo's state (docs, spec, tickets, open runs and PRs), and picks the Kyber playbook, skill or principle for a situation. Hands back one prompt to send; doesn't start the work. Use for /kyber-help, or when asked what to do next with Kyber."
disable-model-invocation: true
metadata:
  kyber-version: "3"
  origin: kyber
---

# Kyber help

Answer the user's question about what to do next or which part of Kyber fits, hand them one prompt they can send, and link the file the answer came from. Don't start the work. A help question asked how, and a run spends real tokens, so let them send the prompt.

A message that asks for work, such as "use kyber to fix this bug", is not a help question. Read the [`kyber`](../kyber/SKILL.md) skill and run it.

This file's folder is `<help>`; the plugin root is `<help>/../..`, or the folder `<help>/.plugin-root` names when that file exists (skills copied by `scripts/install-skills`). On a Cloud Agent VM that file names a folder on the person's machine: run `python3 <help>/../kyber/scripts/kyber_config.py where` and use the `root` it prints. The files this map routes to own the details. Read a file before you quote it, and trust it when it disagrees with this map. The user may not be able to open the installed plugin folder, so link the public copy: `https://github.com/bdegrieckonestream/Kyber/blob/main/` followed by the path from the plugin root. Link a layer's or a personal file by its path on disk.

Adapted from pstack's `poteto-help` (`cursor/plugins@69cc683`) and the main flow in Matt Pocock's `ask-matt` (`mattpocock/skills@26fa27a`), both MIT; the notices are in `licenses/`.

## Find out what they need

Infer the need from the message and the conversation. "What now?", "what's next?" and "where am I?" go to **What to do next**. A named situation, such as "which skill reviews a PR?", goes straight to its section. If the need is still unclear, ask one multiple-choice question with these options, then answer only the section they pick:

- What should I do next here?
- Start a task with `/kyber`
- Pick a skill or playbook for a situation
- Fix a run that went wrong
- Set up or tune Kyber

## Check the state that changes the answer

Run both, from the repo the question is about:

```bash
python3 <help>/../kyber/scripts/kyber_config.py resolve
python3 <help>/scripts/kyber_state.py
```

- **Config.** Never recommend a playbook or skill in the run block's disabled lists. When the question is about pauses, name the check-in level and where it stops. If `~/.kyber/config.json` doesn't exist and the question is about setup, cost, or models, give `/kyber setup`. The run block also lists the layers that loaded, how each slot is filled, and the extensions that replace base skills; mention one only when it changes the answer (for example, an extension that adds a team's PR rules, or `pr.draft`).
- **Repo state.** `kyber_state.py` prints the branch, the newest docs folders, the newest ticket graph split into frontier, skipped and blocked tickets, unfinished Kyber runs for this repo, and a `stage`. It reads dated worklog sessions (`docs/worklog/<date>-<topic>/`) and `docs/specs/`, the `docs-layout` slot's base fallback. When the run block fills `docs-layout`, read the fill and pass each folder it names with `--docs <folder>`. Mention a fact only when it changes the answer.

## What to do next

Work top to bottom. The first item that applies is the answer.

1. **Something waits on the user in this chat.** If the question comes mid-task, follow [`ketchup`](../ketchup/SKILL.md)'s list of what waits on them: every open call, with what they need to decide it from the reply alone. Nothing else is next until those are settled.
2. **An unfinished Kyber run** for this repo (`open run:`). Next is resuming it: `/kyber take over this branch. read the run record <id> and the decision log, find what's done, and continue.` That's the Session pickup playbook. If they abandoned it, `python3 <help>/../kyber/scripts/kyber_run.py finish --run <id> --outcome abandoned` closes it.
3. **A PR for this branch.** If `gh` is available, run `gh pr view --json url,isDraft,reviewDecision,statusCheckRollup`. Failing checks or open review threads: `/kyber check on pr <number>`, which is the Babysit playbook. It never merges. Green: the user marks a draft ready and merges; Kyber never does either.
4. **Work on the branch with no PR.** Uncommitted files or commits ahead of the default branch: `/kyber open the pr`.
5. **Otherwise, the flow.** Kyber's path from idea to merged, by the `stage` the script printed:

| Stage | What's true | Next |
| --- | --- | --- |
| `idea` | No docs yet | Clear and small enough for one session (a bug, a ticket, a small feature): `/kyber <goal and how to tell it's done>`. Fuzzy, or bigger than one session: [`/grill-with-docs`](../grill-with-docs/SKILL.md), which records the grill where the `docs-layout` slot says |
| `spec` | Grill notes, no spec | [`/to-spec`](../to-spec/SKILL.md), which writes the spec where the `docs-layout` slot says. If the grill settled a change that fits one session, `/kyber <goal>` instead |
| `tickets` | A spec, no ticket graph | [`/to-tickets`](../to-tickets/SKILL.md), which splits the spec into a ticket graph and publishes it through the `ticket-batch` slot (by default it only writes the graph file). If the spec fits one session, `/kyber implement <spec path>` |
| `build` | Tickets on the frontier | The whole spec in one run: `/kyber build <spec path>` ([`implement-spec`](../implement-spec/SKILL.md)). One ticket at a time: `/kyber implement <ticket key>` ([`implement`](../implement/SKILL.md)), clearing context between tickets |
| `blocked` | Nothing can start | Name what blocks it: skipped tickets wait on a decision of the user's (their `ready_reason`), blocked ones on their blockers, and a cycle on a fix to the graph |
| `review` | Every ticket done | [`/code-review`](../code-review/SKILL.md) the branch, then `/kyber open the pr` |

The ticket graph doesn't hold tracker status, so the script counts a blocker as done only when `--done` names it. When the run block fills `ticket-tracker`, read the statuses of the graph's tickets through the fill (reading only); for GitHub issues, `gh issue view <number> --json state`. Then rerun with `--done <key>,<key>` for the done ones. Otherwise, say that the frontier assumes no ticket is done yet. A graph whose tickets carry no `ready_for_agent` field counts every ticket as ready.

After a run that went sideways, `/kyber feedback <what went wrong>` records it. If this Kyber version ships a `retro` playbook, suggest it when feedback has piled up.

## Start a task with `/kyber`

`/kyber <task>` picks the playbook, copies its steps into the todo list, stops for the user only where the check-in level says, and ends with proof. A good prompt states the goal and how to tell it's done. It doesn't list skills, because a hand-written sequence drops or reorders steps the playbook keeps. [`references/recipes.md`](references/recipes.md) has prompts to adapt.

Whatever the check-in level, Kyber never merges, never pushes to the default branch, and stops before any write outside the repo (an issue tracker, chat, a wiki, email).

## Pick a skill or playbook

The default answer is `/kyber <task>`, which runs most of the others when its steps need them. Name a skill only when the user wants more or less of something than the playbook gives. Read the skill before you recommend it, and give one example prompt.

| The user wants to | Skill |
| --- | --- |
| Do any non-trivial task with process and proof | [`/kyber`](../kyber/SKILL.md) |
| Know what to do next, or which skill fits | `/kyber-help` |
| Check the agent understood the goal before it starts | [`/in-your-own-words`](../in-your-own-words/SKILL.md) |
| Sharpen an idea by interview, leaving a written trail | [`/grill-with-docs`](../grill-with-docs/SKILL.md) |
| The same interview with nothing written down | [`/grilling`](../grilling/SKILL.md) |
| Turn the conversation into a spec file | [`/to-spec`](../to-spec/SKILL.md) |
| Split a spec into tickets with blocking edges | [`/to-tickets`](../to-tickets/SKILL.md) |
| Build one spec or ticket | [`/implement`](../implement/SKILL.md) |
| Build a whole spec's ticket graph in one run | [`/implement-spec`](../implement-spec/SKILL.md) |
| Build a behavior test-first | [`/tdd`](../tdd/SKILL.md) |
| Settle types and module shape before code that crosses a function boundary | [`/architect`](../architect/SKILL.md) |
| Name a module's shape: depth, seams, adapters | [`/codebase-design`](../codebase-design/SKILL.md) |
| Find places to deepen the codebase | [`/improve-codebase-architecture`](../improve-codebase-architecture/SKILL.md) |
| Sharpen domain terms or record a decision as an ADR | [`/domain-modeling`](../domain-modeling/SKILL.md) |
| Get several attempts at one brief, merged into the best one | [`/arena`](../arena/SKILL.md) |
| Run parallel checks over slices, or race workers, as cloud agents | [`/swarm`](../swarm/SKILL.md) |
| Review a branch against standards and the spec | [`/code-review`](../code-review/SKILL.md) |
| Have different models try to break a diff | [`/interrogate`](../interrogate/SKILL.md) |
| Strip comments before review | [`/no-comments`](../no-comments/SKILL.md) |
| Shape a PR body | [`/pr`](../pr/SKILL.md) |
| Write docs, a README, a PR description, or a commit message to a standard, or review docs | [`/technical-writing`](../technical-writing/SKILL.md) |
| Clean AI tells out of prose | [`/unslop`](../unslop/SKILL.md) |
| Know why code is shaped this way, or where a number came from | [`/why`](../why/SKILL.md) |
| Catch up on this chat since their last message, with every open call listed | [`/ketchup`](../ketchup/SKILL.md) |
| Hear the last reply again in plain words | [`/bro`](../bro/SKILL.md) |
| Keep a decision log during a run, and review it afterward | [`/show-me-your-work`](../show-me-your-work/SKILL.md) |
| Plan a large or cross-cutting change as one rigorous run | [`/figure-it-out`](../figure-it-out/SKILL.md) |
| Vet a performance number before acting on it | [`/benchmark-checklist`](../benchmark-checklist/SKILL.md) |
| Record feedback about a run | `/kyber feedback <note>` |
| Set check-in level, budget, handle, team layers and models | `/kyber setup` |

These are the base skills. A layer can add skills of its own, and a slot fill can name one; route to those by their frontmatter description, and to any skill directory next to this one that the table misses, unless the run block disables it. The `principle-*` directories are covered below.

Close calls:

- `/architect` shapes the change in front of you, in minutes. A layer's system-design method decomposes a whole system, in documents. Default to `/architect`.
- `/grill-with-docs` writes the grill down; `/grilling` keeps nothing.
- `/implement` builds one ticket in this context. `/implement-spec` orchestrates the whole graph across parallel workers.
- `/code-review` checks the branch against standards and the spec. `/interrogate` has other models try to break it.
- `/ketchup` covers this chat. Resuming a whole branch or an unfinished run is the Session pickup playbook.

## Playbooks and principles

Playbooks are step lists inside `/kyber`, not skills, so they have no slash command. Describing the task picks one; these phrases name one directly:

- "check on pr 123" or "babysit this pr" runs Babysit. It drives the PR toward merge-ready and never merges.
- "take over this branch" runs Session pickup.
- "pause safely" runs Pause safely.
- "plan this in phases" runs Multi-phase plan, which writes the plan and doesn't build it.
- "prototype a few options for <x>" runs Prototype.

The Playbooks section of [`poteto-mode`](../poteto-mode/SKILL.md) lists them all. A playbook in the run block's disabled playbooks (by default `autopilot-stack` and `autopilot-full`) doesn't exist for routing; don't offer it.

Principles are one-rule skills that `/kyber` reads and cites. The user steers with their names, as in "apply prove it works. show me the real output."

## Fix a run that went wrong

| Symptom | Fix |
| --- | --- |
| The run stopped more, or less, than they wanted | The check-in level sets the stops. `/kyber setup` changes it; `moderate` stops at requirements, spec and pr |
| A skill they expected didn't run | It may be disabled in the run block, or come from a layer that didn't load (look for a `# warning` in the run block). Name it in the prompt |
| A personal or team rule was ignored | Extensions load only through `/kyber`. Start the task with `/kyber`, and check the run block lists the layer and the extension |
| A model choice had no effect | The run block resolves models at the start of each run. Rerun `/kyber setup`, then start a new run |
| The reply claims success from a green build | Ask for the real command, flow, or stored value. That's the prove-it-works principle |
| The same thing went wrong again | `/kyber feedback <note>`; the retro turns feedback into changes |

## Set up or tune Kyber

- `/kyber setup` asks check-in level, budget, handle, team layers and records folder in one form and writes only what differs from the defaults to `~/.kyber/config.json`.
- A team's skills, extensions and slot fills live in a layer: a `kyber/` folder in the team's repo holding `kyber-layer.json`. Add it to `layers` in `~/.kyber/config.json` (or through `/kyber setup`); the first listed wins.
- Personal rules for a skill go in `~/.kyber/extensions/<base-skill>/SKILL.md`: an extension that names its base skill, uses it unchanged, and adds rules that win over every layer. The README's Skills and extensions section shows the shape.
- To point a slot somewhere else for yourself, set it under `slots` in `~/.kyber/config.json`; that wins over every layer.
- Fix a misbehaving base skill in its own Kyber PR, and a team skill in its layer's repo, not inside the feature work where it went wrong.

## Reply

Lead with the answer. Give at most one example prompt in a code block, adapted from [`references/recipes.md`](references/recipes.md) when one fits, then the link to the file the answer came from. Keep it short unless the user asked for the whole map.
