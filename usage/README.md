# Usage

One **Usage record** per **Run**: which playbook and skills it used, where it stopped for the user, and how long it took. The retro reads these to tag unused skills deprecated and to find checkpoints the user approves unchanged run after run, which are candidates to loosen ([ADR-0003](../docs/adr/0003-feedback-and-usage-in-kyber-repo.md), amended by [ADR-0006](../docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

This folder documents the format; in an installed Kyber it holds no runs. Usage files are written under the run's records folder (`~/.kyber/records/usage/` unless `records` is set), and a team that keeps its records in its own repo checks them with the same `scripts/check_records.py`.

Usage only sees runs that go through `/kyber`. Skills Cursor loads on its own are invisible; that's accepted for now.

## Files

`YYYY-MM.md`, one per month, by the run's start time. Each file is a title, a fixed table header, and one row per run:

```markdown
# Usage 2026-12

| Started (UTC) | Run | Where | Repo | Playbook | Check-ins | Skills | Extensions | Checkpoints | Steps | Minutes | Outcome | Kyber |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-14T19:04Z | 20261214-190400-ab12 | cloud | synapse | bug-fix | moderate | tdd, pr | base/tdd | requirements=approved, pr=changed | 6 | 42 | pr | 0.5.0 |
```

Files are append-only. Rows are never edited or removed, and CI fails a PR that changes lines already on its base.

## Columns

| Column | Value |
| --- | --- |
| Started (UTC) | `YYYY-MM-DDTHH:MMZ` |
| Run | The run id, `YYYYMMDD-HHMMSS-xxxx`. One row per run |
| Where | `local` or `cloud` |
| Repo | The repo the run worked in |
| Playbook | The playbook the router picked |
| Check-ins | The run's check-in level: `heavy`, `moderate` or `none` |
| Skills | Skills the run loaded, joined by `, `, or `-`. A skill loaded through an extension is listed by its base name |
| Extensions | Extensions the router swapped in, as `<layer>/<base>` (`personal`, a team layer's name, or `base`), or `-` |
| Checkpoints | Each checkpoint that stopped the run, as `<tag>=approved` (the user accepted the draft and the recommended answers unchanged), `=changed` (they changed something) or `=rejected` (they stopped the run), or `-` |
| Steps | How many steps the run record holds |
| Minutes | Whole minutes from start to finish |
| Outcome | `pr` (a PR opened), `done` (finished without a PR), `stopped` (the user stopped it), `abandoned` (it couldn't finish) |
| Kyber | The plugin version that ran |

## Writing

The router writes the row at the end of a run with `python3 skills/kyber/scripts/kyber_run.py finish`. Nobody edits these files by hand. `python3 scripts/check_records.py [--root <records folder>]` checks every file, and with `--base` the append-only rule.

The full run record (every step's start, end and attempts, every checkpoint) stays outside the repo in `~/.kyber/runs/<run>.json` and `.md`; the Markdown copy is what gets attached to the run's PR.

Rows land in the run's records folder (`~/.kyber/records/usage/` unless `records` names another), never in this folder on their own; on a cloud agent that folder vanishes with the VM. The retro's first step, `kyber_retro.py collect`, appends the missing rows to the run block's records folder: from the run records attached to PRs (`--search`, `--pr`), and from finished runs in `~/.kyber/runs` (`--local`). A run any records folder already has a row for is skipped.

## What the retro reads

`kyber_retro.py report` reads the rows of every records folder (the run block's, `~/.kyber/records`, and each loaded layer's), counting a run once, and turns them into two proposals:

- **Unused items.** A base skill no row lists, in Skills or as an extension's base, for 60 days, or an extension no row lists under its own `<owner>/<base>`, gets a `metadata.deprecated` tag (`"YYYY-MM-DD: unused for 60 days; ..."`) and a `kyber-version` bump through `kyber_retro.py deprecate`, in its owner's folder: base skills in Kyber, extensions in their layer or in `~/.kyber/extensions/`. That's all: it stays installed and enabled, the router loads it as before, and only a person deletes items. Nothing is judged until the rows reach back 60 days. Routers, skills in `disabled.skills`, and items added less than 60 days ago (by git, where the folder is a repo) are skipped. A tagged item that shows up in a row after its tag date is listed for `deprecate --lift`.
- **Check-in loosening.** For each check-in level runs used, and each checkpoint that level stops at, the count of the most recent stops approved unchanged in a row. `changed` or `rejected` ends the count; a run where that checkpoint didn't stop doesn't affect it. Five in a row makes the checkpoint a candidate. When every checkpoint the level stops at is a candidate, the retro proposes the next level down in the user's own config (check-ins are personal; layers and the base defaults never change for it). Nothing else, feedback text included, counts as evidence.
