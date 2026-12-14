# Kyber setup and update

Read from the `kyber` skill (`SKILL.md` in the folder above this one). `<kyber>` and `<root>` mean what they mean there: `<kyber>` is the `kyber` skill's folder, and `<root>` is the plugin root, or the clone `<kyber>/.plugin-root` names.

## Setup

`/kyber setup` writes `~/.kyber/config.json`. It holds only the keys that differ from `config/defaults.json`, and the router reads it at the start of every run, so nothing else needs regenerating.

1. **Detect models.** List the slugs your `Task` tool's `model` parameter accepts into a temp file. If you can't list any, ask the user to paste the slugs they have. Never write a slug you haven't confirmed. `inherit-parent` and `auto` are always valid.
2. **Validate what's there.** Run `python3 <kyber>/scripts/kyber_config.py resolve --available <file> --format json`. Exit 2 means `~/.kyber/config.json` breaks the schema: show the errors, and fix or remove those keys with the user's answer in the form below. Note the current `checkins`, `budget`, `handle`, `layers` and `records`, every layer warning, and every `is not an available model` warning.
3. **Ask once.** One AskQuestion form:
   - Check-in level: `moderate — stop at requirements, spec and PR` (recommended), `heavy — stop at every checkpoint`, `none — never stop, hard limits still apply`. Mark the current one.
   - Budget: `large — xhigh reasoning`, `medium — high reasoning`, `small — medium reasoning`. Mark the current one; `large` matches the defaults.
   - Handle, the author on their feedback entries: offer the GitHub login (`gh api user --jq .login`) and the local part of `git config user.email`, lowercased, plus `none`.
   - Team layers: offer the current list (recommended when set), `none`, and a free-text answer of comma-separated paths, each a layer folder or a repo with a `kyber/` folder holding `kyber-layer.json` (for example a team skill repo's checkout).
   - Add a team layer (optional): `No` (recommended), and a free-text answer naming a layer repo as `owner/name` (for example `bdegrieckonestream/Kyber-OneStream`), a clone URL, or a local folder.
   - Records folder: `~/.kyber/records` (recommended), plus each loaded layer's `records` folder, for a team that keeps its records in its repo.
   - One question per role that step 2 flagged, offering the detected slugs at `xhigh` or below, `inherit-parent`, and `auto`. A panel role (a list) takes several.
4. **Add the team layer**, only when the user named one. Run `python3 <kyber>/scripts/kyber_install.py add-layer <answer>`. It clones the repo into `~/.kyber/layers/<name>` (or pulls that clone), runs each `scripts/link_*.py` the layer ships (Kyber-OneStream's `link_onestream_developer.py` points its `onestream-developer` link at the user's checkout), checks the layer loads, and appends it to `layers` in `~/.kyber/config.json`. Exit 2 with a link script's error means it couldn't find the checkout it links: ask for that checkout's path in one form and rerun with `--link <path>`. Any other exit 2: show the error and go on without the layer. On success, use its printed `layers` as the team layers in step 5.
5. **Write.** Run `python3 <kyber>/scripts/kyber_config.py setup --checkins <level> --budget <size> --handle <handle|none> --layers <paths|none> --records <path|none> --available <file>`, plus `--role '<role>=<slug>[,<slug>...]'` per role answer. Exit 1 lists roles that still have no available model after the budget is applied; ask those in one more form and rerun with `--role`. Nothing is written until every role resolves.
6. **Report** the file written, its contents, the resolved run block, and the layer added in step 4 with its link script's output.

Setup doesn't migrate old pstack settings, write Cursor rules, or offer to generate verification skills.

### Update

`/kyber setup update` (or `/kyber update`) updates the plugin in place; it asks nothing.

1. Run `python3 <kyber>/scripts/kyber_install.py update`. It runs `git pull --ff-only` in the plugin folder and prints the version and commit before and after. When the skills are copies (`copiedSkills` is set in its JSON), it then re-syncs them from the pulled clone.
2. Exit 2 means the folder isn't a git clone or the pull failed (local edits, a diverged branch, no network or credentials): show the error, and for a folder that isn't a clone, point to the install script (`scripts/install.ps1` or `scripts/install.sh`, or `scripts/install-skills.ps1` or `.sh` for copied skills, per the README). Change nothing yourself.
3. Report `Kyber <old> → <new>` (or "already up to date at <version>") with the two commits. When the version changed, add the matching `CHANGELOG.md` sections from the plugin folder in one or two lines each, and tell the user to restart Cursor or run **Developer: Reload Window** to load the new files.
