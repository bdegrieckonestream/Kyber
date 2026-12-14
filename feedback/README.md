# Feedback

One file per **Feedback entry**: something that went wrong or right in a **Run**, recorded so the retro can turn it into a change to Kyber. Entries never change Kyber on their own; the retro reads the open ones and proposes one PR that the user approves ([ADR-0003](../docs/adr/0003-feedback-and-usage-in-kyber-repo.md), amended by [ADR-0006](../docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

This folder documents the format and ships no entries. Entries are written under the run's records folder: `~/.kyber/records/feedback/` unless the user's `records` setting points somewhere else, such as a team layer's records folder in the team's repo. Kyber's maintainers can point `records` (or `KYBER_RECORDS`) at a clone of this repo to keep entries about Kyber itself here.

Two kinds of author write here:

- **People**, through `/kyber feedback <note>`, the question at the pre-PR checkpoint, or by hand. `author` is the person's handle.
- **Agents**, on their own judgment, when a step or setup took unusually long, retried or failed repeatedly, or waited on infrastructure outside Kyber. There are no fixed time limits: some work legitimately takes a long time, so the agent decides what counts as unusual. `author` is `agent`. Agent entries never stop a run; they wait for the retro, where the user can dismiss them.

`python3 skills/kyber/scripts/kyber_run.py feedback ...` writes an entry and refuses one that CI would reject. `python3 scripts/check_records.py --root <records folder>` checks every entry in a records folder.

## File name

`YYYY-MM-DD-<slug>.md`: the entry's date, then a lowercase hyphenated slug of its title. `kyber_run.py` appends `-2`, `-3` when the name is taken.

## Frontmatter

| Key | Required | Value |
| --- | --- | --- |
| `title` | yes | One line naming the observation |
| `date` | yes | `YYYY-MM-DD`, equal to the file name's date |
| `author` | yes | A lowercase handle, or `agent` |
| `status` | yes | `open`, `addressed` (a retro PR fixed it) or `dismissed` |
| `resolution` | when not `open` | What addressed or dismissed it, for example the retro PR |
| `category` | yes | One **Feedback category**, below |
| `severity` | yes | `low`, `medium` or `high` |
| `run` | no | The run id, when the entry is about a Kyber run |
| `task-type`, `repo`, `playbook`, `step` | no | Where it happened |
| `items` | no | Item versions in play, `skill/<name>`, `playbook/<name>` or `extension/<owner>/<base>` mapped to its `kyber-version`. `kyber_run.py feedback --run` fills it from the run |
| `caught-at`, `earliest-catch` | `requirement-miss` and `defect` only | A **Catch stage**, below |
| `principle` | `principle-drift` only | The principle the run departed from |
| `cost`, `cause`, `fix-target`, `savings` | `slow` and `bottleneck` only | The slow-things shape, below |
| `related` | no | Other file names in this folder about the same thing |
| `source` | no | Where the entry came from, when it wasn't written here first |

## Categories

| Category | Use for |
| --- | --- |
| `requirement-miss` | The result missed something the ticket or the user asked for |
| `defect` | A bug in what the run produced |
| `slow` | A step that took unusually long for reasons inside Kyber's process: too many rounds, the wrong command, waiting on the wrong thing |
| `friction` | A process the user dislikes, even if no time was lost: too many questions, a gate that asks too much |
| `bottleneck` | A delay caused by infrastructure outside Kyber: a missing ready sim, a slow laptop, a tracker's rate limit |
| `clarity` | The user couldn't follow what an agent gave back |
| `principle-drift` | The run departed from one of Kyber's principles; cite it in `principle` |

## Shift left: catch stages

`requirement-miss` and `defect` entries record where the issue was caught and the earliest stage that could have caught it. The retro uses the gap to move catches earlier. The stages, earliest first: `in-run`, `self-review`, `pr-review`, `qa`, `production`. `earliest-catch` can't be later than `caught-at`.

## Slow and bottleneck entries

These use a slow-things shape, so the retro can rank them and roll bottlenecks into a report the user can take to whoever owns the infrastructure:

- `cost`: the observed cost, measured (`74 s`, `19 min`, `about 6 turns`), or `unmeasured`. Take it from the run record's step times when the run has one.
- `cause`: `measured` when the cause was tested, `suspected` when it's a guess. Say which in the `## Cause` section too.
- `fix-target`: the named place a fix would go: a skill, a playbook step, a repo's config, a machine setting.
- `savings`: the expected saving if the fix lands, or `unmeasured`.

## Sections

Every entry has `## What happened`. `slow` and `bottleneck` entries add `## Cause` and `## Fix`; the other categories add `## What was wanted`. Keep what happened (observed) apart from the cause (what we think).

## Repeats

Before writing an entry, search this folder for the same root cause. When one exists, add the new evidence to it instead of writing a new file: `kyber_run.py update <file> --note "<what happened, with numbers>" [--run <id>]` adds a dated `**Update, YYYY-MM-DD.**` paragraph to its `## What happened`.

## Seed entries

Kyber ships none. The 43 entries converted from one person's ADLC logs that used to sit here belong to that person and their team; they're kept in this repo's history at commit `06ed92b` (`feedback/`) and are planned to seed the OneStream team layer's records ([ADR-0006](../docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

## Example

```markdown
---
title: "Spec left out the CSV export the ticket asked for"
date: 2026-12-14
author: jdoe
status: open
category: requirement-miss
severity: high
run: 20261214-190400-ab12
playbook: feature
caught-at: pr-review
earliest-catch: in-run
---

## What happened

The ticket's acceptance criteria named CSV export. The spec and the PR left it out; I caught it reviewing the PR.

## What was wanted

The requirements checkpoint lists every acceptance criterion from the ticket, so a gap shows before the build.
```
