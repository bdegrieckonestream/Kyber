---
name: retro
description: "Use for /kyber retro, on demand or on a schedule: collect run records (cloud ones from their PRs) into the records folder, cluster open feedback from every records folder into one batched proposal, send each change to the repo that owns its item (Kyber, a team layer, or the user's own setup), regenerate the bottleneck report in the records folder, tag items unused for 60 days deprecated, and propose check-in loosening only from checkpoint outcomes."
metadata:
  kyber-version: "1"
  origin: kyber
---

### Retro

Turns open feedback entries and usage records into proposed changes, each sent to the repo that owns the item it changes, for a person to review. Nothing changes until they merge it.

Every script call below is `python3 <kyber>/scripts/kyber_retro.py ...`. It resolves the same config as the run block, so it knows the records folders and the owners:

- **Records folders** (read): the run block's `records` folder, `~/.kyber/records`, and each loaded layer's records folder. The run block's `records` folder is the **destination**: collected records and `BOTTLENECKS.md` go there. Nothing is read from or written to the plugin's own `feedback/` or `usage/`, which hold only the format READMEs.
- **Owners** (written): `base` is Kyber itself, changed in a clone of its repo (the plugin root when it's a clone, otherwise a fresh clone of the repo the plugin was installed from). A layer is changed in the repo that holds its folder, as listed in `layers`. `personal` is the user's own `~/.kyber/` (extensions in `~/.kyber/extensions/<base-skill>/`, settings in `~/.kyber/config.json`).

Formats: `feedback/README.md`, `usage/README.md`, `PRINCIPLES.md` in the plugin.

Ground rules, at every check-in level:

- Base changes must suit every installer. A fix that encodes one team's tools, paths or policy goes in that team's layer, and one person's preference goes in their own `~/.kyber/extensions/`, even when the entry names a base item.
- Bottleneck entries never become changes. They go into `BOTTLENECKS.md` and stay open until the user dismisses one (the infrastructure got fixed, or it no longer matters).
- Usage pruning only adds a deprecated tag. Never add an item to `disabled.skills`, never delete an item or its files, and never propose deleting one; deletion is the owner's call, made outside the retro.
- Check-ins loosen only on checkpoint outcomes in usage (`report`'s loosening section), and only in the user's own config: check-ins are a personal setting, so a loosening never goes to a layer or to the base defaults. Feedback text, including friction entries about too many questions, never loosens a check-in level; those become changes to how a checkpoint asks (batched forms, applied defaults), not to how often it stops.
- Vendored text stays verbatim. A change to a vendored skill or playbook is an extension skill (in the owner's extensions folder) or an edit to Kyber's own files.

1. **Collect** run records into the destination: `collect --search --since <date> --local`. `--search` finds PRs whose body or comments carry a run record (cloud runs leave their records only there) and reads them with `gh`; `--local` adds finished runs in `~/.kyber/runs` whose usage line no records folder has. Use the date of the last retro (the newest `retro PR` resolution in the records folders), or leave `--since` off for the first retro. Collecting skips anything a records folder already holds, so overlap is harmless. Pass `--pr <url>` for a PR the search missed. Read the log: a rejected row or entry is a broken record; write it up as an agent `defect` entry, don't hand-edit it in.
2. **Report**: `report` (add `--format json` when you want the data). It lists the records folders read, then open feedback in clusters (related links, then the place the fix goes) with each cluster's owner and why, the top bottlenecks, items unused for 60 days with their owners, per-checkpoint streaks of unchanged approvals, and the proposals grouped by owner. Then read every open entry in full, not just its row.
3. **Draft the proposal**, grouped by owner. Refine the clusters by root cause: merge two that share a cause, split one that doesn't. Check each cluster's owner against the ground rules and reassign it when the fix belongs elsewhere; give every unassigned cluster an owner. For each cluster, write one of:
   - **Change**: the owner, the item and the edit (with its `kyber-version` bump), why it addresses every entry in the cluster, and the entries it closes. For a `requirement-miss` or `defect`, name the step that would have caught it at its `earliest-catch` stage. A principle broken more than once gets a structural fix (a check, a script, a playbook step) per `encode-lessons-in-structure`.
   - **Outside Kyber**: the fix target is another repo, a machine or a service that isn't an owner here. Say where it would go; the entries stay open.
   - **Dismiss**: why the entries no longer apply.
   Add the deprecation tags from `report` (and lifts for tagged items used again), each under its owner, and a loosening proposal for every candidate checkpoint: when every checkpoint a level stops at is a candidate, the change is the next level down in the user's config; for some but not all, it's a per-checkpoint setting, which Kyber's `config/schema.json` doesn't have yet, so the proposal spells out that base schema change. Agent-written clusters are marked; keep them in, ranked by evidence like any other. [checkpoint: spec]
   The spec stop is one batched form: one question per cluster naming its owner (`Apply as proposed` recommended, `Apply in another owner`, `Keep open`, `Dismiss`), one per loosening candidate (`Loosen` recommended when its streak qualifies), and one multi-select of deprecation tags (all recommended). Record the answers as the plan.
4. **Build** what was approved, one owner at a time:
   - **base**: in the Kyber clone, on a branch from its freshly fetched default branch. Each changed item bumps its `kyber-version` and gets a CHANGELOG line; bump `.cursor-plugin/plugin.json` to the level `scripts/check_versions.py` asks for.
   - **a layer**: in the layer's repo, on a branch from its freshly fetched default branch, following that repo's own rules (`AGENTS.md`, its CI). Bump the `kyber-version` of each item changed.
   - **personal**: edit `~/.kyber/` in place. Apply a loosening with `python3 <kyber>/scripts/kyber_config.py setup --checkins <level>`.
   Tag items with `deprecate <item> ...` (a base skill by name, an extension as `extension/<owner>/<base>`; lift with `deprecate --lift <item>`). It edits the item in its owner's folder, bumps it, and prints the CHANGELOG lines per owner. Point `--kyber` at the Kyber clone when it isn't the plugin root, so base edits land in the clone. [checkpoint: build]
5. **Regenerate the bottleneck report**: `bottlenecks --write`. It writes `BOTTLENECKS.md` at the top of the destination records folder and refuses a path inside the plugin.
6. **Verify** each changed repo as its CI does. For base: `python -m pytest tests/ -q`, `python scripts/check_items.py`, `python scripts/check_playbooks.py`, `python scripts/check_records.py --base origin/<default branch>`, `python scripts/check_versions.py --base origin/<default branch>`. For a layer, its own checks. All pass before any PR opens. [checkpoint: verify]
7. **Open one draft PR per changed repo** (base and each layer) with the `pr` skill as the run block resolves it. Each body is that owner's part of the proposal: per cluster, what changed and the entries it closes (or why it stays open or was dismissed); the deprecation tags; and a link to each other owner's PR. The records-folder changes (collected records, closed entries, `BOTTLENECKS.md`) go in the PR of the repo holding the destination folder, or in a records-only PR when that repo got no other change; with the destination outside any repo they stay local. Retro PRs are always drafts, whatever `pr.draft` says, and the retro never merges them. Personal changes get no PR; list them in the reply. [checkpoint: pr]
8. **Close the entries** each PR addresses, in the folder each one lives in: `close <files> --status addressed --resolution "retro PR <url>"`, and `close <files> --status dismissed --resolution "<the stated reason>"` for dismissals. Commit each status change in the repo holding its records folder, on that repo's retro PR branch, and push; a folder outside any repo just keeps the change. Entries kept open stay untouched.

**Reply:** each PR link with its owner, the personal changes made, clusters applied, kept open and dismissed (with entry counts), items tagged or lifted, loosening proposed and the evidence behind it, and the bottleneck report's path and measured time lost.
