# OneStream team layer (seed for `onestream-developer/kyber/`)

This folder parks the OneStream team content that left the Kyber base plugin when the base became generic (ADR-0006 on the "Layers and slots" base PR). It is laid out exactly as it should land in `datasensesoftware/onestream-developer` under `kyber/`. Nothing here is loaded from this branch, and onestream-developer hasn't been changed.

## Planned layout in onestream-developer

```
onestream-developer/
├── .claude/skills/                       (already there; the layer points at these, no copies)
│   ├── core-jira-ticket/                 ← ticket-tracker slot
│   ├── core-design-patterns/             ← gated by an extension from #11
│   ├── core-designflow-structure/        ← opt-in, from #11
│   └── core-designflow-juval-lowy-critic/
└── kyber/                                ← this folder
    ├── kyber-layer.json                  layer manifest (name onestream, Kyber >=0.6.0 <1.0.0)
    ├── README.md
    ├── extensions/                       one folder per base skill, <base>/SKILL.md
    │   ├── pr/  (+ scripts/)             draft PRs, repo template body, offline validator, OneStream template table
    │   ├── domain-modeling/              glossary, worklog, ADR format and linking rules
    │   ├── grill-with-docs/              grill recorded in a worklog session
    │   ├── to-spec/                      spec in the worklog designs/ folder
    │   └── to-tickets/                   Jira publishing through jira-batch-publish
    ├── skills/                           team skills Kyber-only (not yet here)
    │   └── jira-batch-publish/           ← ticket-batch slot, from #10
    ├── rules/                            kyber-scoped-skills.mdc, from #11
    └── records/                          team feedback and usage (opt-in through `records`)
        └── feedback/                     the 43 seeded entries, from kyber 06ed92b
```

`kyber-layer.json` sets `pr.draft: true` for the team and fills three slots: `ticket-tracker` with `../.claude/skills/core-jira-ticket/SKILL.md` (key pattern `AIENG-` or `XF-`), `ticket-batch` with `skills/jira-batch-publish/SKILL.md`, and `docs-layout` with the worklog rule from the `domain-modeling` extension. It leaves `git.baseBranch` unset: the team repos don't share one default branch. `ui-proof` is unfilled because `os-test-ui` is personal for now (Ben's call); Ben fills it from his own `~/.kyber/config.json`.

## Using it

Each person who wants the team layer adds the onestream-developer checkout to `~/.kyber/config.json`. The entry may name the repo (Kyber looks in its `kyber/` folder) or the `kyber/` folder itself:

```json
{
  "schemaVersion": 1,
  "layers": ["~/repos/onestream-developer"]
}
```

To keep the team's records in the repo so cloud runs can reach them, also set `"records": "~/repos/onestream-developer/kyber/records"`. A cloud agent sees the layer only when onestream-developer is checked out on its VM and `layers` points at it.

## What's here now, and where it came from

| Path | From |
| --- | --- |
| `extensions/pr/` (+ `scripts/`) | `extensions/kyber/pr` at kyber `06ed92b` |
| `extensions/domain-modeling/` | `extensions/kyber/domain-modeling` |
| `extensions/grill-with-docs/` | `extensions/kyber/grill-with-docs` |
| `extensions/to-spec/` | `extensions/kyber/to-spec` |
| `extensions/to-tickets/` | `extensions/kyber/to-tickets` |
| `kyber-layer.json`, `README.md` | New |

The only edits after the moves are links: base-skill links name the Kyber base plugin's `skills/<name>/SKILL.md` instead of a relative path, and `extensions/kyber/domain-modeling` links became `extensions/domain-modeling`. History is reachable through the rename commits on this branch.

**Seeded feedback entries** (43 files, Ben's ADLC `SLOW-THINGS.md` items 1 to 36 and `FEEDBACK.md` F-001 to F-007) aren't copied here: the commit hook's secret scanner flags common words in them, and copying adds nothing history doesn't hold. Take them from kyber `06ed92b`: `git archive 06ed92b feedback | tar -x -C kyber/records`, then delete `kyber/records/feedback/README.md`.

**Ben's personal router extension** (branch names) is in `../personal/bdegrieck/`; it goes to `~/.kyber/extensions/kyber/SKILL.md`, not to the team repo.

## Landing it in onestream-developer

A separate PR in onestream-developer, not part of the Kyber base PR:

```bash
cd <onestream-developer>
git checkout -b <branch>
git --git-dir=<kyber>/.git archive cursor/kyber-onestream-seed-b343 onestream-developer-kyber \
  | tar -x --strip-components=1 --one-top-level=kyber
git --git-dir=<kyber>/.git archive 06ed92b feedback | tar -x -C kyber/records
rm kyber/records/feedback/README.md
```

Then check the layer with the base's scripts (`kyber_config.py resolve` with `layers` pointing at the checkout), and decide how onestream-developer's CI should check the layer's extensions and records.

## Still to move here from the open Kyber PRs

- [#10](https://github.com/bdegrieckonestream/kyber/pull/10): `jira-batch-publish` (to `skills/`), the `kyber/pr` v3 edits (to `extensions/pr/`), the Jira half of the `code-review` extension. `core-jira-ticket` doesn't move: the layer points at onestream-developer's own copy.
- [#9](https://github.com/bdegrieckonestream/kyber/pull/9): an `implement-spec` extension with Jira read-only and the worklog fallback.
- [#11](https://github.com/bdegrieckonestream/kyber/pull/11): the `technical-writing` extension, the `core-design-patterns` and DesignFlow gate extensions (pointing at `.claude/skills/`), and `rules/kyber-scoped-skills.mdc`.
- [#12](https://github.com/bdegrieckonestream/kyber/pull/12): nothing, unless its retro reads the seeded entries as fixtures.
