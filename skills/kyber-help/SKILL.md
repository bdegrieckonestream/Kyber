---
name: kyber-help
description: "Kyber's help desk: says what to do next from the repo's state (worklog, spec, tickets, open runs and PRs), and picks the Kyber playbook, skill or principle for a situation. Hands back one prompt to send; doesn't start the work. Use for /kyber-help, or when asked what to do next with Kyber."
disable-model-invocation: true
metadata:
  kyber-version: "1"
  origin: kyber
---

# Kyber help

Answer Ben's question about what to do next or which part of Kyber fits, hand him one prompt he can send, and link the file the answer came from. Don't start the work. A help question asked how, and a run spends real tokens, so let him send the prompt.

A message that asks for work, such as "use kyber to fix this bug", is not a help question. Read the [`kyber`](../kyber/SKILL.md) skill and run it.

This file's folder is `<help>`; the plugin root is `<help>/../..`. The files this map routes to own the details. Read a file before you quote it, and trust it when it disagrees with this map. Ben may not be able to open the installed plugin folder, so link the public copy: `https://github.com/bdegrieckonestream/kyber/blob/main/` followed by the path from the plugin root.

Adapted from pstack's `poteto-help` (`cursor/plugins@69cc683`) and the main flow in Matt Pocock's `ask-matt` (`mattpocock/skills@26fa27a`), both MIT; the notices are in `licenses/`.

## Find out what he needs

Infer the need from the message and the conversation. "What now?", "what's next?" and "where am I?" go to **What to do next**. A named situation, such as "which skill reviews a PR?", goes straight to its section. If the need is still unclear, ask one multiple-choice question with these options, then answer only the section he picks:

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

- **Config.** Never recommend a playbook or skill in the run block's disabled lists. When the question is about pauses, name the check-in level and where it stops. If `~/.kyber/config.json` doesn't exist and the question is about setup, cost, or models, give `/kyber setup`. If the run block lists extensions, the router uses them in place of their base skills; mention one only when it changes the answer (for example, the `pr` extension opens drafts).
- **Repo state.** `kyber_state.py` prints the branch, the newest worklog sessions, the newest ticket graph split into frontier, skipped and blocked tickets, unfinished Kyber runs for this repo, and a `stage`. Mention a fact only when it changes the answer.

## What to do next

Work top to bottom. The first item that applies is the answer.

1. **Something waits on Ben in this chat.** If the question comes mid-task, follow [`ketchup`](../ketchup/SKILL.md)'s list of what waits on him: every open call, with what he needs to decide it from the reply alone. Nothing else is next until those are settled.
2. **An unfinished Kyber run** for this repo (`open run:`). Next is resuming it: `/kyber take over this branch. read the run record <id> and the decision log, find what's done, and continue.` That's the Session pickup playbook. If he abandoned it, `python3 <help>/../kyber/scripts/kyber_run.py finish --run <id> --outcome abandoned` closes it.
3. **A PR for this branch.** If `gh` is available, run `gh pr view --json url,isDraft,reviewDecision,statusCheckRollup`. Failing checks or open review threads: `/kyber check on pr <number>`, which is the Babysit playbook. It never merges. Green and still a draft: Ben marks it ready and merges; Kyber never does either.
4. **Work on the branch with no PR.** Uncommitted files or commits ahead of the default branch: `/kyber open the pr`.
5. **Otherwise, the flow.** Kyber's path from idea to merged, by the `stage` the script printed:

| Stage | What's true | Next |
| --- | --- | --- |
| `idea` | No worklog session yet | Clear and small enough for one session (a bug, a ticket, a small feature): `/kyber <goal and how to tell it's done>`. Fuzzy, or bigger than one session: [`/grill-with-docs`](../grill-with-docs/SKILL.md), which records the grill in a worklog session |
| `spec` | Grill notes, no spec | [`/to-spec`](../to-spec/SKILL.md), which writes `designs/XXXX-spec-<title>.md`. If the grill settled a change that fits one session, `/kyber <goal>` instead |
| `tickets` | A spec, no ticket graph | [`/to-tickets`](../to-tickets/SKILL.md), which publishes slices to Jira and saves `XXXX-tickets.json` next to the spec. If the spec fits one session, `/kyber implement <spec path>` |
| `build` | Tickets on the frontier | The whole spec in one run: `/kyber build <spec path>` ([`implement-spec`](../implement-spec/SKILL.md)). One ticket at a time: `/kyber implement <ticket key>` ([`implement`](../implement/SKILL.md)), clearing context between tickets |
| `blocked` | Nothing can start | Name what blocks it: skipped tickets wait on a decision of Ben's (their `ready_reason`), blocked ones on their blockers, and a cycle on a fix to the graph |
| `review` | Every ticket done | [`/code-review`](../code-review/SKILL.md) the branch, then `/kyber open the pr` |

The ticket graph doesn't hold Jira status, so the script counts a blocker as done only when `--done` names it. When a Jira skill is installed, read the statuses of the graph's tickets through it (reading only), then rerun with `--done <key>,<key>` for the Done ones. Without one, say that the frontier assumes no ticket is Done yet.

After a run that went sideways, `/kyber feedback <what went wrong>` records it. If this Kyber version ships a `retro` playbook, suggest it when feedback has piled up.

## Start a task with `/kyber`

`/kyber <task>` picks the playbook, copies its steps into the todo list, stops for Ben only where the check-in level says, and ends with proof. A good prompt states the goal and how to tell it's done. It doesn't list skills, because a hand-written sequence drops or reorders steps the playbook keeps. [`references/recipes.md`](references/recipes.md) has prompts to adapt.

Whatever the check-in level, Kyber never merges, never pushes to the default branch, and stops before any write outside the repo (Jira, Teams, Confluence, email).

## Pick a skill or playbook

The default answer is `/kyber <task>`, which runs most of the others when its steps need them. Name a skill only when Ben wants more or less of something than the playbook gives. Read the skill before you recommend it, and give one example prompt.

| Ben wants to | Skill |
| --- | --- |
| Do any non-trivial task with process and proof | [`/kyber`](../kyber/SKILL.md) |
| Know what to do next, or which skill fits | `/kyber-help` |
| Check the agent understood the goal before it starts | [`/in-your-own-words`](../in-your-own-words/SKILL.md) |
| Sharpen an idea by interview, leaving a worklog trail | [`/grill-with-docs`](../grill-with-docs/SKILL.md) |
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
| Catch up on this chat since his last message, with every open call listed | [`/ketchup`](../ketchup/SKILL.md) |
| Hear the last reply again in plain words | [`/bro`](../bro/SKILL.md) |
| Keep a decision log during a run, and review it afterward | [`/show-me-your-work`](../show-me-your-work/SKILL.md) |
| Plan a large or cross-cutting change as one rigorous run | [`/figure-it-out`](../figure-it-out/SKILL.md) |
| Vet a performance number before acting on it | [`/benchmark-checklist`](../benchmark-checklist/SKILL.md) |
| Record feedback about a run | `/kyber feedback <note>` |
| Set check-in level, budget, handle and models | `/kyber setup` |

**Opt-in skills.** No playbook calls these; they run only when asked for by name:

| Ben wants to | Skill |
| --- | --- |
| Design a new product or subsystem with the team's DesignFlow (Righting Software, volatility decomposition) | [`/core-designflow-structure`](../core-designflow-structure/SKILL.md) |
| Have DesignFlow artifacts critiqued in Juval Lowy's voice | [`/core-designflow-juval-lowy-critic`](../core-designflow-juval-lowy-critic/SKILL.md) |
| Apply the team's design-pattern rules (team Python repos only; the router skips it elsewhere) | [`/core-design-patterns`](../core-design-patterns/SKILL.md) |

**Ben's own skills.** Personal skills (`origin: personal`), each named on purpose:

| Ben wants to | Skill |
| --- | --- |
| Roll a legacy OneStream dashboard page over to React in Synapse, in gated stages | [`/os-react-rollover`](../os-react-rollover/SKILL.md) |
| Triage a Sage guide audit: is the guide or the product wrong? | [`/os-guide-triage`](../os-guide-triage/SKILL.md) |
| Bring `localhost:11177` (local Xperiflow) back to 200 | [`/fix-xperiflow`](../fix-xperiflow/SKILL.md) |
| Fast-forward every clean repo to its default branch | [`/sync-repos`](../sync-repos/SKILL.md) |

If a skill directory next to this one is missing from these tables, read its frontmatter and route by its description, unless the run block disables it. The `principle-*` directories are covered below.

Close calls:

- `/architect` shapes the change in front of you, in minutes. A DesignFlow decomposes a whole system for years, in documents. Default to `/architect`.
- `/grill-with-docs` writes the grill into a worklog session; `/grilling` keeps nothing.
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

Principles are one-rule skills that `/kyber` reads and cites. Ben steers with their names, as in "apply prove it works. show me the real output."

## Fix a run that went wrong

| Symptom | Fix |
| --- | --- |
| The run stopped more, or less, than he wanted | The check-in level sets the stops. `/kyber setup` changes it; `moderate` stops at requirements, spec and pr |
| A skill he expected didn't run | It may be disabled in the run block, or an opt-in skill. Name it in the prompt |
| A personal or team rule was ignored | Extensions load only through `/kyber`. Start the task with `/kyber`, and check the run block lists the extension and his handle |
| A model choice had no effect | The run block resolves models at the start of each run. Rerun `/kyber setup`, then start a new run |
| The reply claims success from a green build | Ask for the real command, flow, or stored value. That's the prove-it-works principle |
| The same thing went wrong again | `/kyber feedback <note>`; the retro turns feedback into changes |

## Set up or tune Kyber

- `/kyber setup` asks check-in level, budget and handle in one form and writes only what differs from the defaults to `~/.kyber/config.json`.
- Personal rules for a skill go in an extension skill at `extensions/<handle>/<base-skill>/SKILL.md` in the Kyber repo: it names its base skill, uses it unchanged, and adds rules that win. The README's Skills and extensions section shows the shape.
- Fix a misbehaving skill in its own Kyber PR, not inside the feature work where it went wrong.

## Reply

Lead with the answer. Give at most one example prompt in a code block, adapted from [`references/recipes.md`](references/recipes.md) when one fits, then the link to the file the answer came from. Keep it short unless Ben asked for the whole map.
