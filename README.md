# kyber

kyber is a Cursor plugin that gives agent work one front door. Type `/kyber <task>` and a router picks a playbook, copies its steps into the todo list, runs them, and proves the result. pstack's poteto-mode is the backbone; Matt Pocock's skills, onestream-developer skills and personal skills plug into playbook steps.

## Status

Version `0.2.0` added pstack, vendored verbatim from `cursor/plugins@69cc683`: the `poteto-mode` router with its 22 playbooks under `skills/poteto-mode/playbooks/`, and the 39 skills they use. Version `0.3.0` added Matt Pocock's skills, vendored verbatim, and the team extension skills on top of them. Version `0.4.0` added the `/kyber` router (`skills/kyber/`) and `/kyber setup`. Version `0.5.0` added run records and feedback capture. Version `0.6.0` adds `/kyber-help`, the team docs standard on `technical-writing`, the opt-in DesignFlow pair, `core-design-patterns` for team Python repos, and Ben's personal skills. The day-one playbooks and the retro arrive in later phases; see `CHANGELOG.md`.

## The router

`/kyber <task>` runs `skills/kyber/SKILL.md`. It resolves the config with `skills/kyber/scripts/kyber_config.py`, loads `poteto-mode` with Kyber's rules on top, picks a playbook, copies its steps into the todo list tagged with checkpoints, and stops only where the check-in level says. The resolved check-in level, disabled items, model roles and extensions travel into every subagent kickoff as one block, which stands in for pstack's `~/.cursor/rules/pstack-models.mdc`. Subagents start by reading `skills/kyber/worker.md`.

`/kyber setup` detects the model slugs the session can use, validates the merged config, asks for the check-in level, budget and handle in one form, and writes only the keys that differ from the defaults to `~/.kyber/config.json`.

`rules/kyber-start.mdc` is an always-applied rule that tells agents to start tasks with `/kyber`. `rules/kyber-scoped-skills.mdc` makes the opt-in and repo-scoped skills below follow their team extension's gate outside `/kyber` too.

`/kyber-help` answers "what should I do next?" without starting the work. `skills/kyber-help/scripts/kyber_state.py` reads the repo (branch, worklog sessions, the newest spec and ticket graph with its frontier, unfinished Kyber runs) and names a stage on the path from idea to merged; the skill maps that stage to the next prompt and hands it back. It also routes "which skill fits?" questions, skipping anything disabled in the config.

Vendored text still names playbooks by their upstream path, `playbooks/<name>.md`. The router maps that to `playbooks/<name>/PLAYBOOK.md`, so the vendored files stay as upstream wrote them. The one exception is `babysit`, whose file-relative `../references/` link became `../../references/` when the playbook moved into its folder.

## Run records and feedback

Every `/kyber` run keeps a run record with `skills/kyber/scripts/kyber_run.py`: when each step started and ended, how often it retried, how each checkpoint went (`approved`, `changed`, `rejected`, or `passed` when it didn't stop), and which skills and extensions it loaded. The record lives in `~/.kyber/runs/`; at the end of the run its Markdown copy goes on the PR and one line goes into `usage/YYYY-MM.md`.

Feedback entries go in `feedback/`, one file each. Ben writes them with `/kyber feedback <note>` or answers the question at the pre-PR checkpoint. Agents write their own when a step or setup ran unusually long, retried, or waited on infrastructure, judged case by case with no fixed time limit. `feedback/README.md` and `usage/README.md` define the formats. The records are data, not plugin behavior, so a PR that only adds records needs no version bump. Nothing changes Kyber automatically; the retro (a later phase) turns open entries into one PR for Ben.

Records are written to the plugin folder when it's a writable clone of this repo, otherwise to `~/.kyber/records/` (override with `KYBER_RECORDS`). Nothing is committed or pushed for you.

## Skills and extensions

`skills/<name>/SKILL.md` holds vendored skills. Their text is upstream's, unedited; the frontmatter `metadata` records `origin`, `upstream-repo`, `upstream-path` and the full `upstream-commit`. Skills written in this repo use `origin: kyber` (for the team, such as the router) or `origin: personal` (one person's) and carry no `upstream-*` keys.

`extensions/<owner>/<base-skill>/SKILL.md` holds extension skills, the only way to customize a vendored skill. Each one names its base skill, uses it unchanged, and adds rules that take precedence. Owner is `kyber` for team extensions (`origin: kyber`) and a person's handle for personal ones (`origin: personal`); `metadata.extends` names the base skill. Extensions sit outside `skills/`, so Cursor doesn't load them on their own; the router swaps one in when its base skill fires, picking the person's extension (from the `handle` config key) over the team's over the base. Team extensions today: `pr`, `domain-modeling`, `grill-with-docs`, `to-spec`, `to-tickets`, `technical-writing` (onestream-developer's docs layout, "people, not users", and its doc review procedure), `core-design-patterns`, `core-designflow-structure`, `core-designflow-juval-lowy-critic`. Personal: `bdegrieck/kyber` (branch names).

Three skills come from onestream-developer (`DataSenseSoftware/onestream-developer@b4c5cc9`, `origin: onestream-developer`), vendored like the others:

- `core-designflow-structure` and `core-designflow-juval-lowy-critic` are **opt-in**: no playbook calls them, and their extensions let them run only when Ben asks for a DesignFlow or the work is inside a `designflows/<name>/` folder. A playbook's design step uses `architect`.
- `core-design-patterns` applies only in **team Python repos**, where onestream-developer's architecture rules are the house standard. Its extension checks the repo first; elsewhere it's skipped in favor of `codebase-design` and the subtract-first principles.

Ben's own skills ship as `origin: personal` in `skills/`: `os-react-rollover`, `os-guide-triage`, `fix-xperiflow` and `sync-repos`, ported from `ben-datasense-workflows@609e2b8`. Each keeps its own `feedback.md` where it had one.

## Install locally

Clone the repo straight into Cursor's local plugin folder. Symlinks do not work: Cursor skips symlinks in that folder that point outside it.

Windows (PowerShell):

```powershell
git clone https://github.com/bdegrieckonestream/Kyber.git "$env:USERPROFILE\.cursor\plugins\local\kyber"
```

macOS or Linux:

```bash
git clone https://github.com/bdegrieckonestream/Kyber.git ~/.cursor/plugins/local/kyber
```

Then run **Developer: Reload Window** in Cursor and open **Customize**. **kyber** should be listed among the plugins. Update with `git pull` in that folder and reload.

Before installing, uninstall the pstack marketplace plugin. Cursor loads both copies of a same-named skill rather than replacing one.

## Configuration

`config/defaults.json` ships the defaults. `config/schema.json` describes the shape. Per-user overrides live outside the repo in `~/.kyber/config.json` (or `$KYBER_HOME/config.json`) and merge over the defaults: objects key by key, while lists and values replace. `/kyber setup` writes that file; `python3 skills/kyber/scripts/kyber_config.py resolve` prints what a run will use.

| Key | Default | Meaning |
| --- | --- | --- |
| `checkins` | `moderate` | Where the router pauses: `heavy` at every checkpoint, `moderate` at requirements, spec and PR, `none` never |
| `disabled.skills`, `disabled.playbooks` | empty | Names the router skips. They stay installed |
| `handle` | unset | Your `extensions/<handle>/` folder, whose extensions win over the team's |
| `models.budget` | `large` | Reasoning budget: `large` (xhigh), `medium` (high), `small` (medium). Lowers each default role's effort by 0, 1 or 2 steps; roles you set yourself are used as written |
| `models.roles` | pstack's role defaults | Model per role. `inherit-parent` or `auto` runs the role on the parent chat model |
| `models.blocked` | empty | Glob patterns removed from every role. A role left empty runs on the parent model |

A `schemaVersion` change is a plugin major version bump.

## CI

`.github/workflows/ci.yml` checks that `config/schema.json` is a valid JSON Schema, `config/defaults.json` matches it, the schema rejects a bad value, `.cursor-plugin/plugin.json` matches Cursor's plugin manifest schema, and `CHANGELOG.md` has a section for the manifest version. It also runs these gates:

| Script | Fails when |
| --- | --- |
| `scripts/check_items.py` | A `SKILL.md`, `PLAYBOOK.md` or extension `SKILL.md` lacks frontmatter `name` (equal to its folder), `description`, or `metadata` with a quoted `kyber-version`, a known `origin` (kyber's metadata keys must be strings; other upstream keys are left as written), and, unless `origin` is `kyber` or `personal`, `upstream-repo`, `upstream-path` and a full `upstream-commit` SHA. An extension also needs `metadata.extends` equal to its folder, naming a skill in `skills/`, and `origin: kyber` under `extensions/kyber/`, else `personal`. Also fails on flat `playbooks/<name>.md` files |
| `scripts/check_versions.py` (pull requests) | A changed item keeps its `kyber-version`; `plugin.json` is not bumped by the required level; `CHANGELOG.md` has no section for the new version or no line per changed item; a playbook's body changed but its `description` did not, and its CHANGELOG line doesn't say `description still accurate` (upstream re-syncs, which change `upstream-commit`, are exempt) |
| `scripts/check_records.py` | A `feedback/` entry breaks the format in `feedback/README.md` (name, frontmatter, the fields its category needs, sections), a `usage/` file breaks the table in `usage/README.md`, or (with `--base`, on pull requests) a usage file lost or changed lines it had at the base |
| `scripts/check_playbooks.py` | A playbook or its `local-addendum.md` hands skill selection to a person ("ask the user which skill", "let the user choose", "offer the options"), or uses a checkpoint tag other than `[checkpoint: requirements|design|spec|build|verify|pr]` |

Every pull request bumps `plugin.json` and adds a `CHANGELOG.md` section, unless it only touches `feedback/` and `usage/`. The required level is the highest of: major for a change under a router skill (`kyber`, or the skill folder holding `playbooks/`) or a `schemaVersion` change; minor for an added, removed or changed playbook, an added or removed skill or extension, or another schema change; patch for a changed skill or extension, or any other file. Below `1.0.0`, a minor bump satisfies a major requirement. A changelog line names the item and its new version, for example:

```markdown
## 0.4.0

- playbook `feature` v1 → v2: Verify step calls the repo verification skill.
- skill `grilling` v1: added.
- skill `ask-matt` removed: folded into grilling.
- extension `kyber/pr` v2 → v3: validator runs before the draft opens.
```

Run the same checks locally:

```bash
pip install -r requirements-dev.txt
check-jsonschema --check-metaschema config/schema.json
check-jsonschema --schemafile config/schema.json config/defaults.json
python -m pytest tests/
python scripts/check_items.py
python scripts/check_playbooks.py
python scripts/check_records.py
python scripts/check_versions.py --base origin/main   # after committing
```

`tests/fixtures/base/` is a small valid plugin tree; each folder under `tests/fixtures/items`, `playbooks` and `versions` overlays it with one broken (`fail-*`, errors listed in `expect.txt`) or fixed (`pass-*`) change.

## Licenses

kyber vendors MIT-licensed work. The notices are in `licenses/`:

- `licenses/pstack-MIT.txt`: pstack, Copyright (c) 2026 Lauren Tan. `kyber-help` is adapted from pstack's `poteto-help`
- `licenses/mattpocock-MIT.txt`: Matt Pocock's skills, Copyright (c) 2026 Matt Pocock. Identical to the `LICENSE` of `mattpocock/skills` at the pinned commit; it covers `codebase-design`, `code-review`, `domain-modeling`, `grilling`, `grill-with-docs`, `implement`, `implement-spec`, `improve-codebase-architecture`, `pr`, `tdd`, `to-spec` and `to-tickets`, plus the flow map `kyber-help` adapts from `ask-matt`

The onestream-developer skills are vendored from an internal DataSenseSoftware repo, which ships no license file.
