# kyber

kyber is a Cursor plugin that gives agent work one front door. Type `/kyber <task>` and a router picks a playbook, copies its steps into the todo list, runs them, and proves the result. pstack's poteto-mode is the backbone; Matt Pocock's skills, onestream-developer skills and personal skills plug into playbook steps.

## Status

Version `0.2.0` added pstack, vendored verbatim from `cursor/plugins@69cc683`: the `poteto-mode` router with its 22 playbooks under `skills/poteto-mode/playbooks/`, and the 39 skills they use. Version `0.3.0` adds Matt Pocock's skills, vendored verbatim, and the team extension skills on top of them. The `/kyber` router, feedback capture and the agents arrive in later phases; see `CHANGELOG.md`.

## Skills and extensions

`skills/<name>/SKILL.md` holds vendored skills. Their text is upstream's, unedited; the frontmatter `metadata` records `origin`, `upstream-repo`, `upstream-path` and the full `upstream-commit`.

`extensions/<owner>/<base-skill>/SKILL.md` holds extension skills, the only way to customize a vendored skill. Each one names its base skill, uses it unchanged, and adds rules that take precedence. Owner is `kyber` for team extensions and a person's handle for personal ones. Extensions sit outside `skills/`, so Cursor doesn't load them on their own; the router swaps one in when its base skill fires. Team extensions today: `pr`, `domain-modeling`, `grill-with-docs`, `to-spec`, `to-tickets`.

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

Before installing the later phases, uninstall the pstack marketplace plugin. Cursor loads both copies of a same-named skill rather than replacing one.

## Configuration

`config/defaults.json` ships the defaults. `config/schema.json` describes the shape. Per-user overrides will live outside the repo in `~/.kyber/config.json` and merge over the defaults key by key.

| Key | Default | Meaning |
| --- | --- | --- |
| `checkins` | `heavy` | Where the router pauses: `heavy` at every checkpoint, `moderate` at requirements, spec and PR, `none` never |
| `disabled.skills`, `disabled.playbooks` | empty | Names the router skips. They stay installed |
| `models.budget` | `large` | Reasoning budget: `large` (xhigh), `medium` (high), `small` (medium) |
| `models.roles` | pstack's role defaults | Model per role. `inherit-parent` or `auto` runs the role on the parent chat model |
| `models.blocked` | empty | Glob patterns removed from every role |

A `schemaVersion` change is a plugin major version bump.

## CI

`.github/workflows/ci.yml` checks that `config/schema.json` is a valid JSON Schema, `config/defaults.json` matches it, the schema rejects a bad value, `.cursor-plugin/plugin.json` matches Cursor's plugin manifest schema, and `CHANGELOG.md` has a section for the manifest version. It also runs three gates on skills and playbooks:

| Script | Fails when |
| --- | --- |
| `scripts/check_items.py` | A `SKILL.md` or `PLAYBOOK.md` lacks frontmatter `name` (equal to its folder), `description`, or `metadata` with a quoted `kyber-version`, a known `origin` (kyber's metadata keys must be strings; other upstream keys are left as written), and, unless `origin: personal`, `upstream-repo`, `upstream-path` and a full `upstream-commit` SHA. Also fails on flat `playbooks/<name>.md` files |
| `scripts/check_versions.py` (pull requests) | A changed item keeps its `kyber-version`; `plugin.json` is not bumped by the required level; `CHANGELOG.md` has no section for the new version or no line per changed item; a playbook's body changed but its `description` did not, and its CHANGELOG line doesn't say `description still accurate` (upstream re-syncs, which change `upstream-commit`, are exempt) |
| `scripts/check_playbooks.py` | A playbook or its `local-addendum.md` hands skill selection to a person ("ask the user which skill", "let the user choose", "offer the options"), or uses a checkpoint tag other than `[checkpoint: requirements|design|spec|build|verify|pr]` |

Every pull request bumps `plugin.json` and adds a `CHANGELOG.md` section. The required level is the highest of: major for a change under the router skill (the skill folder holding `playbooks/`) or a `schemaVersion` change; minor for an added, removed or changed playbook, an added or removed skill, or another schema change; patch for a changed skill or any other file. Below `1.0.0`, a minor bump satisfies a major requirement. A changelog line names the item and its new version, for example:

```markdown
## 0.4.0

- playbook `feature` v1 → v2: Verify step calls the repo verification skill.
- skill `grilling` v1: added.
- skill `ask-matt` removed: folded into grilling.
```

Run the same checks locally:

```bash
pip install -r requirements-dev.txt
check-jsonschema --check-metaschema config/schema.json
check-jsonschema --schemafile config/schema.json config/defaults.json
python -m pytest tests/
python scripts/check_items.py
python scripts/check_playbooks.py
python scripts/check_versions.py --base origin/main   # after committing
```

`tests/fixtures/base/` is a small valid plugin tree; each folder under `tests/fixtures/items`, `playbooks` and `versions` overlays it with one broken (`fail-*`, errors listed in `expect.txt`) or fixed (`pass-*`) change.

## Licenses

kyber vendors MIT-licensed work. The notices are in `licenses/`:

- `licenses/pstack-MIT.txt`: pstack, Copyright (c) 2026 Lauren Tan
- `licenses/mattpocock-MIT.txt`: Matt Pocock's skills, Copyright (c) 2026 Matt Pocock. Identical to the `LICENSE` of `mattpocock/skills` at the pinned commit; it covers `codebase-design`, `code-review`, `domain-modeling`, `grilling`, `grill-with-docs`, `implement`, `implement-spec`, `improve-codebase-architecture`, `pr`, `tdd`, `to-spec` and `to-tickets`
