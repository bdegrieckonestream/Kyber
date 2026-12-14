# ADR-0003: Feedback and usage records live in the Kyber repo

## Status

Proposed; amended by [ADR-0006](0006-generic-base-with-team-and-personal-layers.md): records default to `~/.kyber/records/`, and a user points `records` at a repo (a team layer's or Kyber's own) when cloud runs need to reach them.

## Date

2026-12-14

## Context

Kyber improves through feedback: Ben's explicit notes, agents' self-reports on slow steps and infrastructure waits, and records of which playbooks and skills each run used. Kyber runs both in local Cursor and in Cursor cloud agents, so the records need a home both can write to, and the changes they lead to need to land somewhere reviewable.

## Decision

Feedback entries and usage records are plain files in the Kyber repo itself. Feedback goes in `feedback/`, one dated markdown file per entry, with an author field from day one so teammates can add entries later. Usage goes in `usage/`, as append-only monthly files with one short line per run and no extra model calls. Nothing changes Kyber automatically: the retro playbook reads open entries and proposes changes as one PR that Ben approves, in the same repo the records live in.

## Considered Options

- **Local-only storage (for example under `~/.kyber`).** Rejected: cloud agents can't reach it.
- **An external tracker or database.** Rejected: another system to run, and fixes would land somewhere other than the records that motivated them.

## Consequences

Usage only sees runs that go through `/kyber`; skills Cursor loads on its own are invisible, which is accepted for now. The repo accumulates operational data that isn't documentation, so it stays out of `docs/`.

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md`
