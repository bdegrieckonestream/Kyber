---
name: divergence-review
description: "Check a ticket set or a plan against the spec it came from, in a fresh context, and report what diverged: acceptance criteria dropped or narrowed, work nobody asked for, criteria with no way to check them, and (for tickets) a broken blocking graph. Builds a coverage table and returns PASS, PASS WITH DECISIONS or RETURN. Reports only, never fixes, and runs at most two rounds per document. Use when a build run starts on a spec's tickets, when a plan is about to be built, or when you inherit someone else's tickets or plan."
metadata:
  kyber-version: "1"
  origin: kyber
---

# Divergence review

Divergence is what gets lost between a spec and the document built from it: a criterion dropped, a criterion quietly narrowed, or work added that nobody asked for. A build run turns tickets into code without a person reading each one, so anything the tickets lost becomes code. This review catches it while fixing it still costs a paragraph.

Built on onestream-developer's `core-adlc-divergence-review`, rewritten for Kyber's specs, tickets, slots and check-in levels.

| Mode | Reviews | Against |
| --- | --- | --- |
| `tickets` | A ticket set: the ticket graph file next to the spec, and each ticket's text | The spec |
| `plan` | A plan or design for one change | The spec, or the ticket it implements when there is no spec |

**You report. You never fix.** Don't edit the spec, the tickets, the graph file or the plan. The caller fixes, then asks for another round.

## Fresh context

A document can't audit itself: the context that wrote it shares its blind spots.

- If you wrote the document under review in this conversation, stop and reply: "Divergence review needs a fresh context. Start a subagent with this skill, the mode and the document paths only." Don't review it yourself.
- The caller passes the mode, the paths (or ticket keys) and where to write the report. Nothing else: no summary, no hints about what to look for. A caller writing a kickoff for this skill sends only those.
- Read every document in full yourself. Ticket titles hide what the bodies say.

## Inputs

| Mode | Needs |
| --- | --- |
| `tickets` | Spec path; graph file path, or the ticket keys when there is no graph file; report path |
| `plan` | Spec or ticket; plan path; report path |

Read tickets through the run block's `ticket-tracker` slot, read-only. If a ticket can't be read, say which one and review the rest; an unreadable ticket is a BLOCKER.

Stop and report instead of reviewing when the spec has no acceptance criteria to review against, the graph file and the tickets disagree on which tickets exist, or an input is missing. Say what's missing and who produces it (`to-spec` writes specs, `to-tickets` writes tickets and the graph file).

## Steps

1. **Read cold.** The spec first, then the document under review, each in full.
2. **Build the coverage table before forming opinions.** Use the spec's `AC-n` ids where it has them; number any other requirement, constraint or closed decision `R-n`. For each row, record what delivers it and what checks it.

   | ID | Criterion (short) | Delivered by | Checked by |
   | --- | --- | --- | --- |
   | AC-1 | Export returns a downloadable file | PROJ-101 | PROJ-101 acceptance criteria: `pytest tests/test_export.py::test_download` |
   | AC-4 | Exports over 100k rows are refused with a clear message | missing | missing |

   Rows with `missing` are the main finding. Coverage is counting; do it before judging anything else.
3. **Run the checks** below.
4. **Write the report** (format below) to the path the caller gave.
5. **Return** the report path and the verdict line to the caller.

### Checks, both modes

| # | Check | Look for |
| --- | --- | --- |
| 1 | Survival | Every `AC-n` and `R-n` is delivered by something named. Narrowing counts: "all formats" became CSV, "every caller" became one. |
| 2 | Invention | Every ticket, phase or task traces to a row. Work nobody asked for is a decision nobody took. |
| 3 | Checkability | Every row is checked by a named command, test or recorded live check. "Add tests" isn't one. A build run later needs one passing check per criterion, so a criterion with no check here fails later. |
| 4 | Open questions | The spec's open questions and assumptions are still open, not quietly settled in the document's favor. |

### Checks, `tickets` mode

| # | Check | Look for |
| --- | --- | --- |
| 5 | Vertical slices | Each ticket delivers behavior someone can use through the real entry point. Tickets split by layer (types, then storage, then API, then UI) fail, and so does a tests-only ticket. |
| 6 | Graph | No cycles. Every blocking edge names a real dependency (shared code, data, an API the other ticket adds), not a preferred order. Tickets with no edge between them don't edit the same files. Across repos, a frontend ticket that calls new backend behavior is blocked by the backend ticket. |
| 7 | Readiness | A ticket marked ready for an agent has every acceptance criterion checkable by a command or test and no human decision pending. One marked not ready names its reason. |
| 8 | Context | An implementer can build each ticket from the ticket, the spec sections it cites and the repo, with nothing else. "Update the relevant files" fails. |
| 9 | Graph file | The graph file's keys, repos, readiness and edges match the tickets. |

### Checks, `plan` mode

| # | Check | Look for |
| --- | --- | --- |
| 5 | Mechanism | Every criterion has a concrete mechanism in the plan (a function, an endpoint, a component), not a restatement of the criterion. |
| 6 | Rejected options | An option the spec rejected stays rejected unless the plan says why. |

## Severity

| Severity | Means | Effect |
| --- | --- | --- |
| BLOCKER | Building it as written builds the wrong thing, or builds something nobody can check | Fixed before the build starts |
| DECISION | The document settles something the spec doesn't support | Needs a recommended option; the caller applies it or asks |
| NOTE | Worth knowing, changes nothing that gets built | None |

Every finding quotes the line and names the ticket, or names the row nothing covers, so it can be checked in 30 seconds. BLOCKER means the wrong thing gets built, not "I'd have worded it differently". Every DECISION states the recommended option and why, and whether that option changes what the spec requires.

A clean document gets a clean report. Padding a report with findings teaches people to skip the review.

## Report

The caller names the path. In a build run it's `divergence.md` in the run directory. Elsewhere, put it next to the spec, as `<spec name>-divergence.md`, unless the `docs-layout` slot names a place for reviews. A second round appends `## Round 2` to the same file.

```markdown
# Divergence report: <title>

**Mode:** tickets | plan
**Reviewed:** <graph file path and ticket keys, or plan path>
**Against:** <spec path>
**Round:** 1 | 2
**Verdict:** PASS | PASS WITH DECISIONS (<n>) | RETURN

## Blockers
**B1: <one line>**
<What diverged, quoted. Which AC-n or R-n it breaks. What must change.>

## Decisions
**D1: <one line>** | Recommended: <option>, because <reason> | Changes requirements: yes | no

## Uncovered rows
<Only the rows with `missing`. "None" when there are none.>

## Notes
- <at most 5, one line each>
```

| Result | Verdict |
| --- | --- |
| No blockers, no decisions | PASS |
| No blockers, some decisions | PASS WITH DECISIONS (n) |
| Any blocker | RETURN, naming what must change |

## Rounds

At most two rounds per document. After round 1 returns RETURN or decisions, the caller fixes what it owns and starts a new fresh reviewer for round 2 with the same inputs. After round 2, nothing loops again: what's still open goes to a person (in a Kyber run, through a checkpoint). Never start a third round yourself, and never review your own fix.

## For the caller

- Apply a DECISION's recommended option yourself when it doesn't change what the spec requires, and list each one you applied in your reply. One that changes requirements (drops or narrows a criterion, adds scope) waits for a person.
- A BLOCKER you can fix in files your run owns (the graph file, the run plan, your ledger), fix and re-review. A BLOCKER that needs a ticket or spec edit outside the repo is a write outside the repo, which needs a checkpoint first.
- Record the verdict and what you did about each finding where your run keeps its decisions (a build run's decision trail).

## Stop when

| Sign | Do |
| --- | --- |
| You wrote the document in this context | Refuse; ask for a fresh reviewer with only the paths |
| You're editing a reviewed document | You've become the author. Undo it and report instead |
| You read titles but not bodies | Read the bodies |
| A dozen NOTEs and nothing else | You're padding. Look again for `missing` rows |
| You're about to write "looks good" with no table | Build the table; it is the review |
