# kyber

kyber is a Cursor plugin that gives agent work one front door. Type `/kyber <task>` and a router picks a playbook, copies its steps into the todo list, runs them, and proves the result. pstack's poteto-mode is the backbone; Matt Pocock's skills, onestream-developer skills and personal skills plug into playbook steps.

## Status

Version `0.1.0` is the scaffold: a loadable plugin with no skills, playbooks or agents yet. They arrive in later phases; see `CHANGELOG.md`.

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

`.github/workflows/ci.yml` checks that `config/schema.json` is a valid JSON Schema, `config/defaults.json` matches it, the schema rejects a bad value, `.cursor-plugin/plugin.json` matches Cursor's plugin manifest schema, and `CHANGELOG.md` has a section for the manifest version.

Run the same checks locally:

```bash
pip install check-jsonschema
check-jsonschema --check-metaschema config/schema.json
check-jsonschema --schemafile config/schema.json config/defaults.json
```

## Licenses

kyber vendors MIT-licensed work. The notices are in `licenses/`:

- `licenses/pstack-MIT.txt`: pstack, Copyright (c) 2026 Lauren Tan
- `licenses/mattpocock-MIT.txt`: Matt Pocock's skills, Copyright (c) 2026 Matt Pocock
