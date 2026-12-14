# kyber-onestream (seed)

This folder seeds the separate `kyber-onestream` repo: the OneStream team layer for the Kyber base plugin. It was parked here when the base became generic ([ADR-0006](../docs/adr/0006-generic-base-with-team-and-personal-layers.md) on the base PR). Nothing in this folder is loaded from this branch.

## What's here

| Path | What it is | From |
| --- | --- | --- |
| `kyber-layer.json` | The layer manifest the base router discovers: name, compatible Kyber range, extensions folder, records folder, config overlay (`pr.draft: true`) and slot fills (`ticket-tracker`, `ticket-batch`, `docs-layout`) | New |
| `extensions/pr/` (+ `scripts/`) | Draft PRs, the repo PR template as the body, the offline validator, the OneStream template table, the `os-test-ui` question | `extensions/kyber/pr` at `06ed92b` |
| `extensions/domain-modeling/` | Glossary, worklog, ADR format and linking rules | `extensions/kyber/domain-modeling` |
| `extensions/grill-with-docs/` | Grill recorded in a worklog session | `extensions/kyber/grill-with-docs` |
| `extensions/to-spec/` | Spec in the worklog `designs/` folder | `extensions/kyber/to-spec` |
| `extensions/to-tickets/` | Jira publishing through `jira-batch-publish` | `extensions/kyber/to-tickets` |

The only edits after the move are links: base-skill links now name the base plugin's `skills/<name>/SKILL.md` instead of a relative path, and `extensions/kyber/domain-modeling` links became `extensions/domain-modeling`. Each file's history is reachable through the rename commit on this branch.

**Seeded feedback entries** (43 files, Ben's ADLC `SLOW-THINGS.md` items 1 to 36 and `FEEDBACK.md` F-001 to F-007) are not copied here: the secret scanner flags common words in them, and copying would add nothing that history doesn't already hold. Take them from `feedback/` at kyber commit `06ed92b` (`git archive 06ed92b feedback | tar -x -C <kyber-onestream>`), skipping `feedback/README.md`. They become this layer's `feedback/`, which `records: "."` points at.

**Ben's personal router extension** moved to `../personal/bdegrieck/extensions/kyber/SKILL.md` (branch names). It isn't team content: copy it to `~/.kyber/extensions/kyber/SKILL.md`.

## Seeding the repo

```bash
git clone https://github.com/bdegrieckonestream/kyber.git kyber-seed && cd kyber-seed
git checkout cursor/kyber-onestream-seed-b343
git subtree split --prefix=kyber-onestream -b onestream-seed
git push <kyber-onestream remote> onestream-seed:main
```

Then add the feedback entries as above, `.cursor-plugin/plugin.json` (name `kyber-onestream`, own SemVer), a CHANGELOG, and CI that runs the base's check scripts against this tree with its own origins (`onestream-developer`, `kyber`).

## Still to move here (from the open base PRs)

- From [#10](https://github.com/bdegrieckonestream/kyber/pull/10): `core-jira-ticket`, `jira-batch-publish`, the `kyber/pr` v3 edits, and the Jira half of the `code-review` extension.
- From [#9](https://github.com/bdegrieckonestream/kyber/pull/9): an `implement-spec` extension with Jira read-only and the worklog fallback; set `git.baseBranch` here only if every team repo shares one.
- From [#11](https://github.com/bdegrieckonestream/kyber/pull/11): the `technical-writing` extension, `core-design-patterns` and its extension, the DesignFlow pair and their extensions, `rules/kyber-scoped-skills.mdc`.

`os-test-ui` is personal for now (Ben's decision): it fills the `ui-proof` slot from Ben's `~/.kyber/config.json`, not from this layer.

## Install

Clone next to Kyber in Cursor's local plugin folder; the base router finds any sibling folder holding `kyber-layer.json`:

```bash
git clone <kyber-onestream url> ~/.cursor/plugins/local/kyber-onestream
```
