# Usage

One **Usage record** per **Run**: which playbook and skills it used, where it stopped for Ben, and how long it took. The retro reads these to tag unused skills deprecated and to find checkpoints Ben approves unchanged run after run, which are candidates to loosen ([ADR-0003](../docs/adr/0003-feedback-and-usage-in-kyber-repo.md)).

Usage only sees runs that go through `/kyber`. Skills Cursor loads on its own are invisible; that's accepted for now.

## Files

`YYYY-MM.md`, one per month, by the run's start time. Each file is a title, a fixed table header, and one row per run:

```markdown
# Usage 2026-12

| Started (UTC) | Run | Where | Repo | Playbook | Check-ins | Skills | Extensions | Checkpoints | Steps | Minutes | Outcome | Kyber |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-14T19:04Z | 20261214-190400-ab12 | cloud | synapse | bug-fix | moderate | tdd, pr | kyber/pr | requirements=approved, pr=changed | 6 | 42 | pr | 0.5.0 |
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
| Extensions | Extensions the router swapped in, as `<owner>/<base>`, or `-` |
| Checkpoints | Each checkpoint that stopped the run, as `<tag>=approved` (Ben accepted the draft and the recommended answers unchanged), `=changed` (he changed something) or `=rejected` (he stopped the run), or `-` |
| Steps | How many steps the run record holds |
| Minutes | Whole minutes from start to finish |
| Outcome | `pr` (a PR opened), `done` (finished without a PR), `stopped` (Ben stopped it), `abandoned` (it couldn't finish) |
| Kyber | The plugin version that ran |

## Writing

The router writes the row at the end of a run with `python3 skills/kyber/scripts/kyber_run.py finish`. Nobody edits these files by hand. `python3 scripts/check_records.py` checks every file here, and with `--base` the append-only rule.

The full run record (every step's start, end and attempts, every checkpoint) stays outside the repo in `~/.kyber/runs/<run>.json` and `.md`; the Markdown copy is what gets attached to the run's PR.
