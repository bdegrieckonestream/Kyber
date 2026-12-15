# ADR-0007: Post-PR follow-up is an opt-in, fail-closed skill, not a playbook step

## Status

Proposed

## Date

2026-12-15

## Context

Kyber's run ends when the PR is open. `open-pr` says opening a PR doesn't start a babysit, and the phase-plan grill settled "No PR babysitter for now" (decision 74): add one only if feedback shows PR follow-up is a bottleneck. The ADLC comparison found that follow-up after the PR opens is where ADLC is strongest, and that what makes an unattended CI loop safe is how it fails: a status poll that errors must read as unknown, never as zero failures. Kyber's hard limits (never merge, never push to the default branch, no write outside the repo without a checkpoint) apply to anything added.

## Decision

Post-PR follow-up ships as an **opt-in skill**, `drive-to-green`, that no playbook calls. A person has to ask for it. `open-pr` stays no-babysit by default and its text doesn't change. This amends phase-plan decision 74: the skill now exists, but nothing starts it.

The skill fails closed:

- A check's state is `passing`, `failing`, `pending` or `UNKNOWN`. A failed poll, a missing or signed-out tool or a PR with no results is `UNKNOWN`, never "0 failing" and never green.
- On a draft PR it works on CI only, and does not touch review threads. On a PR that isn't a draft it lists unresolved threads and acts on none.
- It auto-fixes only typos, lint failures the repo's own tool reports, and clear bugs (reproduced, cause in the log, fix local and small). Everything else is reported and left alone.
- It never merges, never marks a draft ready, never approves, never pushes to the default branch, and never writes to the ticket tracker.
- It stops after `driveToGreen.maxFixRounds` fix rounds, a Kyber config key that defaults to 2.

It reads CI status through a new **`ci-status` slot**, so the base names no CI product. A team layer fills the slot (OneStream's with the CircleCI MCP server); with no fill, the fallback is `gh pr checks`. This adds `ci-status` to the slots [ADR-0006](0006-generic-base-with-team-and-personal-layers.md) lists, and amends it.

## Considered Options

- **Add a babysit step to `open-pr`, on by default.** Rejected: it makes every run end later and more autonomously than the user asked, and it leaves the run on a cloud VM that may be gone by the time CI finishes.
- **Wait for feedback to show PR follow-up is a bottleneck (the status quo of decision 74).** Rejected: the skill costs nothing for anyone who doesn't ask for it, and opt-in is the same evidence-gathering, since the retro sees when it was used.
- **Name the CircleCI MCP server in the base as the CI source.** Rejected: the base is generic (ADR-0006), and the next team would have to fork it. A slot costs one entry in the public interface.
- **A fixed round cap in the skill.** Rejected: how many attempts are worth making is a preference, and a config key costs one line in the defaults and schema.
- **Ship it with a runtime guard against merging.** Deferred, not rejected: plugin hooks don't run on managed Cloud Agents, so a guard would cover only local runs. The limits stay prose until a guard is worth that gap.

## Consequences

`drive-to-green` becomes a public skill name, and `ci-status` a public slot name: after 1.0.0, renaming either is a major bump. The `driveToGreen.maxFixRounds` key is additive, so `schemaVersion` doesn't change. Because nothing calls it, `kyber-help` is the only discovery path besides the user typing its name; usage records will show whether it is used. The tracker stays read-only in the base, so even "In Review" is moved by a person or a team layer's slot, not by this skill. Its tools come from the setup readiness check ([ADR-0008](0008-post-pr-tools-readiness-is-reported-never-stored.md)).

## Related ADRs

- Amends [ADR-0006](0006-generic-base-with-team-and-personal-layers.md): the slot list gains `ci-status`. Ticket writes stay behind a team layer's slots.
- Needs [ADR-0008](0008-post-pr-tools-readiness-is-reported-never-stored.md) for its tools.

## Design Source

`docs/worklog/2026-12-15-adlc-requirements/brainstorming/0001-grill-adlc-requirements.md`
