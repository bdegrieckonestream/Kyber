# AGENTS.md

## Domain terms

### Running work

**Router**:
Kyber's single front door: it takes a task and picks the **Playbook** for it.
_Avoid_: Dispatcher, entry skill

**Playbook**:
An ordered set of **Steps** for one task type, ending in **Proof**.
_Avoid_: Workflow, recipe, mode

**Step**:
One unit of work in a **Playbook**, carried into the todo list of a **Run**.
_Avoid_: Task, stage

**Run**:
One pass of a **Playbook** on a single task, from routing to **Proof**.
_Avoid_: Session, execution, job

**Batch**:
Several tickets from one prompt, run as one **Run** per ticket that share their setup and end in one triage report.
_Avoid_: Bulk run, multi-run

**Run record**:
The timed account of one **Run**: each **Step**'s start, end and attempts, each **Checkpoint**'s outcome, and the skills used. Its summary becomes the **Usage record**.
_Avoid_: Run log, trace, transcript

**Proof**:
Evidence at the end of a **Run** that the result works.
_Avoid_: Verification output, sign-off

**RED review gate**:
The review of a **Run**'s failing acceptance tests against its acceptance criteria, by an agent that didn't write them, after which those tests are frozen.
_Avoid_: Test gate, red check

**Build playbook**:
The one **Playbook** that builds a spec's tickets, or a queue of separate changes, with fresh workers and independent verification.
_Avoid_: Autopilot, implementation run

**Divergence review**:
A fresh-context check of tickets or a plan against the spec they came from, before any code is written.
_Avoid_: Plan review, spec audit

**Decision trail**:
The append-only log of why a **Run** made each decision, with a pointer to the evidence for each.
_Avoid_: Audit log, run log, ledger

**PR shape**:
How a **Build playbook** run splits its work into pull requests: one per repo, stacked per ticket, or independent per ticket.
_Avoid_: PR strategy, PR mode

**Checkpoint**:
A point in a **Playbook** where the **Run** may stop for the user before continuing.
_Avoid_: Gate, approval step, pause

**Check-in level**:
How many **Checkpoints** actually stop a **Run** for the user.
_Avoid_: Autonomy setting, interaction mode

**Drive-to-green**:
An **Opt-in skill** that follows an open pull request's checks and fixes only small, clear failures, and reports `UNKNOWN` when it can't tell.
_Avoid_: Babysitter, autopilot, CI loop

**Post-PR tools**:
What **Drive-to-green** needs once a pull request is open: a signed-in `gh`, a source of CI status, and on a cloud VM a `GH_TOKEN`. Setup reports whether they are ready and never stores them.
_Avoid_: CI setup, PR credentials

**Design signal**:
A review finding whose answer is to revisit the design or spec, not to patch the diff; the other kind is a local fix.
_Avoid_: Architectural issue, blocker

### Feedback

**Shift left**:
The principle that an issue should be caught at the earliest possible point in a **Run**, not in QA or production.
_Avoid_: Fail fast, early testing

**Feedback entry**:
One recorded observation about a **Run**, written by the user or by an agent, of what went wrong or right.
_Avoid_: Note, issue, complaint, lesson

**Feedback category**:
The single kind a **Feedback entry** belongs to, chosen from a fixed set.
_Avoid_: Tag, label, type

**Catch stage**:
The point at which an issue was found, from inside the **Run** through PR review and QA to production.
_Avoid_: Detection phase, found-in

**Principle drift**:
A **Run** departing from one of Kyber's stated principles.
_Avoid_: Process violation, rule break

**Bottleneck**:
A delay caused by infrastructure outside Kyber, such as a missing ready sim on a cloud agent.
_Avoid_: Blocker, slowness

**Bottleneck report**:
The running, generated ranking of open **Bottlenecks** (and slow steps) by time lost, generated into `BOTTLENECKS.md` in the records folder to take to whoever owns that infrastructure.
_Avoid_: Slow-things log, infra report

**Retro**:
The **Playbook** that turns open **Feedback entries** into proposed changes, each in the repo of the **Owner** of the item it changes, for a person to approve.
_Avoid_: Review, post-mortem, learn loop

**Owner**:
Where a change to an item goes: `base` (Kyber itself), a **Layer** by name, or `personal` (the user's own `~/.kyber/`). The **Retro** opens one PR per owner repo.
_Avoid_: Maintainer, target repo

**Loosening candidate**:
A **Checkpoint** approved unchanged at several stops in a row at one **Check-in level**, which the **Retro** proposes to stop less often.
_Avoid_: Auto-approve, trusted checkpoint

**Usage record**:
A one-line record of which **Playbook** and skills a **Run** used.
_Avoid_: Telemetry, analytics, log

### Skills

**Personal style**:
A coding preference of one person's that applies only where the repo's own rules allow it.
_Avoid_: House style, personal rule

**Deprecated**:
A skill marked as replaced or unused; it stays in Kyber until the user decides to remove it.
_Avoid_: Retired, obsolete, legacy

**Extension skill**:
A skill that names a base skill, uses it unchanged, and adds rules that take precedence over it.
_Avoid_: Addendum, local addendum, override, wrapper, plugin

**Base**:
The generic Kyber plugin: its skills, playbooks, router and `extensions/base/`, fit for anyone who installs it.
_Avoid_: Core, default layer

**Layer**:
A folder outside the **Base**, holding `kyber-layer.json`, that adds a team's skills, **Extension skills**, **Slot** fills and defaults; personal extensions in `~/.kyber/extensions/` act as the top layer.
_Avoid_: Team plugin, overlay, profile

**Slot**:
A named capability a **Playbook** step needs that varies by team or person, such as the UI proof or the ticket tracker, filled by a **Layer** or the user and otherwise by the **Base** fallback.
_Avoid_: Hook, plug point, adapter

**Opt-in skill**:
A skill Kyber ships but no **Playbook** calls by default; it runs only when asked for.
_Avoid_: Optional skill, extra
