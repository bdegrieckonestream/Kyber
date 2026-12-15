# ADR-0008: Setup reports post-PR tool readiness and never stores secrets

## Status

Proposed

## Date

2026-12-15

## Context

`drive-to-green` ([ADR-0007](0007-opt-in-fail-closed-drive-to-green.md)) needs `gh` signed in and a source of CI status. On a Cursor Cloud VM a missing `GH_TOKEN` is found only after the PR is open. Kyber's setup already promises that a cloud run is never blocked for lack of a setup, and it keeps config in `~/.kyber/config.json` and optionally a config repo that gets pushed to GitHub.

## Decision

Setup includes a **post-PR tools** check that only reports. It states whether `gh auth status` succeeds, whether the CircleCI MCP server is connected (if not, CI status falls back to `gh pr checks`), and, on a cloud VM, whether `GH_TOKEN` is set. It writes nothing, never blocks or fails setup, and never stores, copies, logs or prints a secret: `GH_TOKEN` shows only as `set` or `not set`, with no value, length or prefix. It never asks the user to paste a token; a missing tool gets a one-line pointer to the fix.

## Considered Options

- **Store the token in Kyber's config.** Rejected: the config can be published to a config repo and is read on every run, so a secret there would travel with it. This keeps secrets where the platform already keeps them (the `gh` login, the Cloud Agent's secrets).
- **Ask the user to paste a token during setup.** Rejected: a token pasted into a chat lands in transcripts and run records.
- **Fail setup when a tool is missing.** Rejected: it contradicts "a cloud run is never blocked for lack of a setup", and a person who never uses `drive-to-green` would be stopped for a tool they don't need.
- **No check; let `drive-to-green` find out.** Rejected: on a cloud VM that is after the PR is open and the person has left. The skill still re-checks when it starts, and stops with `UNKNOWN` if a tool is missing.

## Consequences

Setup output gains a block that is advice only, so a user can ignore it. Nothing is persisted, so a tool added later is seen the next time the check runs. The check names the CircleCI MCP server in the base plugin, which is team-leaning content in a generic base (ADR-0006); the requirements doc raises a `ci-status` slot as the alternative, and the choice is open until the spec.

## Related ADRs

- Supports [ADR-0007](0007-opt-in-fail-closed-drive-to-green.md).
- Same boundary as [ADR-0003](0003-feedback-and-usage-in-kyber-repo.md) and [ADR-0006](0006-generic-base-with-team-and-personal-layers.md): records and config that can be pushed to a repo hold no secrets.

## Design Source

`docs/worklog/2026-12-15-adlc-requirements/brainstorming/0001-grill-adlc-requirements.md`
