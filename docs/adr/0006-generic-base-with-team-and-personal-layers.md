# ADR-0006: Kyber is a generic base; team and personal content live in layers

## Status

Proposed; amended by [ADR-0007](0007-opt-in-fail-closed-drive-to-green.md): the slot list gains `ci-status`, filled by a team layer, with `gh pr checks` as the base fallback.

## Date

2026-12-14

## Context

Kyber was designed for Ben first: grill decision 1 ("teammates may install it later, but nothing is designed for them now") and decision 6 ("Kyber is the single home" for every workflow skill Ben uses, which also answered round 1's question about moving personal and onestream-developer skills in). The goal is now a base anyone can install. On 0.5.0 every installer got OneStream's PR rules, Jira keys, worklog paths and draft-only PRs through `extensions/kyber/`, Ben's branch rule shipped in the plugin, and runs wrote feedback into the installer's clone of the repo.

## Decision

Kyber is a generic base plugin. Team and personal content lives outside it, in **layers**, and playbooks reach team-specific capabilities only through named **slots**.

- **Extension search path.** For each base skill the router loads the first extension it finds in: `~/.kyber/extensions/<skill>/` (personal), then each team layer in the order the `layers` key of `~/.kyber/config.json` lists them, then the plugin's own `extensions/base/<skill>/`, then the base skill alone. The base ships only generic extensions, under `extensions/base/`. The `handle` key no longer selects a folder; it is only the feedback author.
- **Layers.** A layer is a folder holding `kyber-layer.json` (`config/layer.schema.json`): its name, the Kyber range it supports, its extensions folder, an optional records folder, defaults for `pr`, `git`, `ticket` and `disabled`, and slot fills. A `layers` entry may name the layer folder, or a repo that holds the layer in a `kyber/` folder, so a team keeps its layer next to the skills it already maintains. The OneStream layer is planned for `datasensesoftware/onestream-developer` under `kyber/`. Layers are found only through `layers`, never by scanning. The user's config wins over every layer, and the first listed layer wins over later ones. A broken or mismatched layer is skipped with a warning.
- **Slots.** `ui-proof`, `ticket-tracker`, `ticket-batch`, `docs-layout` and `branch-naming`. A playbook step names the slot, not a skill. The user's `slots` config fills it first, then the first layer that fills it, else the router's generic fallback.
- **Settings for team policy.** `pr.draft` (off in the base; a layer or the user turns it on) and `git.baseBranch` (unset means the repo's default branch).
- **Records.** Feedback and usage go to `~/.kyber/records/` unless the user's `records` key names another folder, such as a team layer's records folder in the team's repo. The base repo ships the formats and no entries.
- **Wording.** Base text says "the user", not Ben.

This supersedes grill decisions 1 and 6. It amends [ADR-0001](0001-extension-skills-only-customization.md): extensions are still the only customization mechanism, but owner folders inside the plugin give way to the search path above. It amends [ADR-0003](0003-feedback-and-usage-in-kyber-repo.md): records leave the plugin by default, and cloud reachability comes from pointing `records` at a team or maintainer repo.

## Considered Options

- **One repo, team items disabled by default.** Rejected: `disabled` only hides items from the router, and Cursor still loads every shipped skill for every installer.
- **A separate team plugin repo (`kyber-onestream`), found as a sibling plugin folder.** Rejected in favor of the team's existing skill repo: onestream-developer already owns `core-jira-ticket`, `core-design-patterns` and the DesignFlow pair, so the layer can point at them in place rather than vendoring copies.
- **Kyber stays Ben's, others fork it.** Rejected: every fork has to re-strip team and personal content on each update.

## Consequences

Team behavior comes back only for people who list the team layer, so Ben's own config must name it (and his personal router extension and `os-test-ui` fill move to `~/.kyber/`). A cloud agent sees a layer only when its repo is checked out on the VM and `layers` points at it. The extension contract, the slot names and shapes, `kyber-layer.json` and the run block become Kyber's public interface; after 1.0.0, changing them is a major bump. Open base PRs that name team skills in playbooks must call slots instead.

## Related ADRs

- Amends [ADR-0001](0001-extension-skills-only-customization.md) and [ADR-0003](0003-feedback-and-usage-in-kyber-repo.md).

## Design Source

`docs/worklog/2026-12-11-kyber-phase-plan/brainstorming/0001-grill-kyber-phase-plan.md` (decisions 1 and 6, superseded), and the Kyber plugin scope audit of 2026-12-14.
