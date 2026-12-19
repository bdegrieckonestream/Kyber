# kyber

kyber is a Cursor plugin that gives agent work one front door. Type `/kyber <task>` and a router picks a playbook, copies its steps into the todo list, runs them, and proves the result. pstack's poteto-mode is the backbone, and Matt Pocock's skills plug into playbook steps. Kyber is a generic base: a team adds its own rules and skills as a **layer** in its own repo, and a person adds theirs in `~/.kyber/` ([ADR-0006](docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

## Status

Version `0.2.0` added pstack, vendored verbatim from `cursor/plugins@69cc683`: the `poteto-mode` router with its 22 playbooks under `skills/poteto-mode/playbooks/`, and the 39 skills they use. Version `0.3.0` added Matt Pocock's skills, vendored verbatim, and the team extension skills on top of them. Version `0.4.0` added the `/kyber` router (`skills/kyber/`) and `/kyber setup`. Version `0.5.0` added run records and feedback capture. Version `0.6.0` makes the base generic: layers, slots, `pr.draft` and `git.baseBranch`, and records in `~/.kyber/records/`; the team and personal content moved out. Version `0.7.0` lets layers declare skills. Version `0.8.0` adds the one-step install and `/kyber setup update`. Version `0.9.0` adds the day-one playbooks. Version `0.10.0` adds the build playbook. Version `0.11.0` adds `/kyber-help`. Version `0.12.0` adds the retro; see `CHANGELOG.md`.

## The router

`/kyber <task>` runs `skills/kyber/SKILL.md`. It resolves the config with `skills/kyber/scripts/kyber_config.py`, loads `poteto-mode` with Kyber's rules on top, picks a playbook, copies its steps into the todo list tagged with checkpoints, and stops only where the check-in level says. The resolved check-in level, disabled items, model roles and extensions travel into every subagent kickoff as one block, which stands in for pstack's `~/.cursor/rules/pstack-models.mdc`. Subagents start by reading `skills/kyber/worker.md`.

`/kyber setup` detects the model slugs the session can use, validates the merged config, asks for the check-in level, budget, handle, team layers and records folder in one form, and writes only the keys that differ from the defaults to `~/.kyber/config.json`.

`rules/kyber-start.mdc` is an always-applied rule that tells agents to start tasks with `/kyber`.

`/kyber-help` answers "what should I do next?" without starting the work. `skills/kyber-help/scripts/kyber_state.py` reads the repo (branch, the newest docs folders with their specs and ticket graph, unfinished Kyber runs) and names a stage on the path from idea to merged; the skill maps that stage to the next prompt and hands it back. It reads dated `docs/worklog/` sessions, `docs/specs/` (the `docs-layout` fallback), and any folder a `docs-layout` fill names (`--docs`). It also routes "which skill fits?" questions, including skills a layer adds, and skips anything disabled in the config.

Vendored text still names playbooks by their upstream path, `playbooks/<name>.md`. The router maps that to `playbooks/<name>/PLAYBOOK.md`, so the vendored files stay as upstream wrote them. The one exception is `babysit`, whose file-relative `../references/` link became `../../references/` when the playbook moved into its folder.

## Layers and slots

Kyber ships nothing team- or person-specific. Those live in layers:

| Layer | Where | Holds |
| --- | --- | --- |
| Personal | `~/.kyber/extensions/<skill>/SKILL.md`, plus `slots` in `~/.kyber/config.json` | Your extensions (for example your branch-name rule on the `kyber` router) and slot fills |
| Team | A folder holding `kyber-layer.json`, usually a `kyber/` folder in the team's own skill repo, listed in `layers` in `~/.kyber/config.json` | The team's skills, extensions, slot fills, and defaults for `pr`, `git`, `ticket` and `disabled` |
| Base | This plugin's `skills/` and `extensions/base/` | Generic skills, playbooks and extensions |

The router loads the first extension it finds for a skill: personal, then each team layer in the order `layers` lists them, then base. Your config wins over every layer's defaults. A layer is never found by scanning, so a team repo checked out on your machine does nothing until you list it:

```json
{
  "schemaVersion": 1,
  "layers": ["~/repos/team-skills"]
}
```

An entry may name the layer folder itself or a repo whose `kyber/` folder holds `kyber-layer.json`. `config/layer.schema.json` describes the manifest:

```json
{
  "layerVersion": 1,
  "name": "acme",
  "kyber": ">=0.6.0 <1.0.0",
  "extensions": "extensions",
  "skills": ["skills", "../.claude/skills"],
  "records": "records",
  "config": { "pr": { "draft": true } },
  "slots": {
    "ticket-tracker": { "skill": "../skills/acme-tickets/SKILL.md", "pattern": "\\bACME-\\d+\\b" }
  }
}
```

`skills` lists skills the layer brings, each entry a skill folder or a folder of them, relative to the layer folder; the example covers the layer's own `skills/` and skills the repo already keeps in `.claude/skills/`. They count as base skills: the run block lists them under `# layer skills`, `disabled.skills` can turn them off, and an extension (the layer's, another layer's, or yours) can extend them. The first layer to declare a name wins, and a skill Kyber ships always wins over a layer's. Without `skills`, a layer can only extend Kyber's own skills.

A **slot** is a capability a playbook step needs that differs by team: `ui-proof`, `ticket-tracker`, `ticket-batch`, `docs-layout` and `branch-naming`. Steps name the slot; the run block says how it's filled (your `slots`, else the first layer's, else the base fallback in `skills/kyber/SKILL.md`). A fill can give a `skill` (a name, or a path to its `SKILL.md`, relative to the layer folder), a `when`, a ticket key `pattern`, and a `rule`.

## Day-one playbooks

Kyber's own playbooks live in `skills/kyber/playbooks/`, and the router picks them before poteto-mode's. Each runs on a vendored playbook or skill and replaces its numbered steps, so the vendored text stays as upstream wrote it.

| Playbook | For | Runs on |
| --- | --- | --- |
| `fix-bug` | A bug ticket, an error, a regression, or several tickets in one prompt | poteto-mode Bug fix and Matt's `diagnosing-bugs`; a regression test by default, and a batch of tickets shares one setup per environment and ends in one triage table |
| `small-feature` | A small feature or one ticket, one repo, one PR | poteto-mode Feature, and `tdd` with the RED review gate (one failing acceptance test per criterion, reviewed, then frozen) |
| `review-code` | Reviewing a PR or branch the run didn't write | `code-review`; posts one non-blocking review only after a checkpoint |
| `open-pr` | Opening the PR at the end of any playbook | poteto-mode Opening a PR and `pr`; a draft when `pr.draft` is on; reviewers, labels and milestone per `pr.repos`; screenshots and videos embedded inline from GitHub (`kyber_pr_media.py`), never as Cursor links |
| `build` | A spec's tickets, or a queue of separate changes, built by fresh workers | Matt's `implement-spec` through `extensions/base/implement-spec/`, and `divergence-review` |

Every proof step re-runs the checks on the rebased branch and shows one passing test or live check per acceptance criterion. Tickets are read through the `ticket-tracker` slot and browser changes are proved through the `ui-proof` slot, so a team layer decides which tracker and which UI check a run uses.

The `build` playbook (ADR-0005) plans the frontier and a PR shape per repo (`integration`, `stacked` or `independent`), has a fresh `divergence-review` check the tickets against the spec before any code (two rounds at most), builds each ticket with a fresh worker in a local worktree or Cursor Cloud, then runs one review and fix pass and an independent verify per repo. Workers carry liveness and stale-state guards, and the run keeps a decision trail next to its ledger. PRs target `git.baseBranch` and are drafts when `pr.draft` is on. It replaces pstack's `autopilot-stack` and `autopilot-full`, which stay disabled.

## Run records and feedback

Every `/kyber` run keeps a run record with `skills/kyber/scripts/kyber_run.py`: when each step started and ended, how often it retried, how each checkpoint went (`approved`, `changed`, `rejected`, or `passed` when it didn't stop), and which skills and extensions it loaded. The record lives in `~/.kyber/runs/`; at the end of the run its Markdown copy goes on the PR and one line goes into `usage/YYYY-MM.md`.

Feedback entries go in `feedback/`, one file each. You write them with `/kyber feedback <note>` or answer the question at the pre-PR checkpoint. Agents write their own when a step or setup ran unusually long, retried, or waited on infrastructure, judged case by case with no fixed time limit. `feedback/README.md` and `usage/README.md` define the formats. The records are data, not plugin behavior, so a PR that only adds records needs no version bump. Nothing changes Kyber automatically; the retro turns open entries into draft PRs, one per repo that owns a changed item, for a person to approve.

Records go to `~/.kyber/records/` (with `feedback/` and `usage/` inside) unless the `records` key names another folder, for example a team layer's records folder in the team's repo so cloud runs can reach it. `KYBER_RECORDS` overrides both. They never go into the plugin folder on their own, and nothing is committed or pushed for you. This repo's `feedback/` and `usage/` hold only the format READMEs.

## The retro

`/kyber retro` runs the `retro` playbook (`skills/kyber/playbooks/retro/PLAYBOOK.md`), on demand or from a scheduled automation, with `skills/kyber/scripts/kyber_retro.py` doing the counting. It reads the records folders (the run block's `records` folder, `~/.kyber/records`, and each loaded layer's records folder), never this repo's `feedback/` or `usage/`:

- **Collect.** Brings in records no records folder has yet, into the run block's records folder: run records attached to PRs (a cloud run leaves nothing else behind; the attached Markdown embeds its usage line and feedback entries), plus finished runs in `~/.kyber/runs`. Collecting twice changes nothing.
- **A PR per owner.** Clusters open feedback by `related` links and fix target into one batched proposal answered in a single form, and names each cluster's owner: base Kyber, a team layer, or the user's own `~/.kyber/`. What's approved is built in each owner's repo as one draft PR per repo (personal changes are made in place), and the entries a PR fixes are marked `addressed` where they live.
- **Bottleneck report.** `BOTTLENECKS.md` is generated by the retro at the top of the run block's records folder, never in the plugin. It ranks open bottleneck and slow entries by time lost, in the slow-things shape (observed cost, measured or suspected cause, fix target, expected savings), to take to whoever owns that infrastructure. Bottlenecks never become changes.
- **Unused items.** A base skill, or a layer's or personal extension, that no `/kyber` run loaded for 60 days gets a `metadata.deprecated` tag in its owner's folder. Nothing is disabled or deleted; that stays a person's call.
- **Check-ins.** Loosening is proposed only from checkpoint outcomes in usage, and only in the user's own config: five stops in a row approved unchanged make a checkpoint a candidate.

`PRINCIPLES.md` lists the principles a `principle-drift` entry may cite.

## Skills and extensions

`skills/<name>/SKILL.md` holds vendored skills. Their text is upstream's, unedited; the frontmatter `metadata` records `origin`, `upstream-repo`, `upstream-path` and the full `upstream-commit`. Skills written in this repo use `origin: kyber` and carry no `upstream-*` keys. Team and personal skills don't ship here; they live in layers. The one exception is the OneStream UI and bug-repro set below, which the maintainer asked to ship in the base too.

`extensions/base/<base-skill>/SKILL.md` holds Kyber's own extension skills, the only way to customize a vendored skill. Each one names its base skill (`metadata.extends`), uses it unchanged, adds rules that take precedence, and uses `origin: kyber`. Extensions sit outside `skills/`, so Cursor doesn't load them on their own; the router swaps one in when its base skill (Kyber's, or one a layer declares in `skills`) fires, picking a personal extension over a team layer's over the base's (see **Layers and slots**). Base extensions today: `tdd` (seams at a build checkpoint, the RED review gate), `code-review` (default fixed point, spec through the `ticket-tracker` slot, evidence per finding), and `diagnosing-bugs` (a Synapse or Xperiflow bug builds its loop on the surface `os-bug-repro` brings up; other bugs follow `diagnosing-bugs` alone). The team extensions that used to live in `extensions/kyber/` moved out ([ADR-0006](docs/adr/0006-generic-base-with-team-and-personal-layers.md)).

### OneStream UI proof and bug repro

These come from the OneStream layer ([`bdegrieckonestream/Kyber-OneStream`](https://github.com/bdegrieckonestream/Kyber-OneStream) at `2989b97`), so they work without listing that layer:

| Item | What it does |
| --- | --- |
| `skills/os-test-ui` | Verifies a Synapse UI PR in the browser against a local Xperiflow engine, with Playwright claims, clips, screenshots and an auditor's pass/fail report. Windows-first; a Linux Cloud Agent VM runs Synapse with `scripts/stack.sh`. Setup: its `SETUP.md`. The step-by-step procedure is in `references/procedure.md` |
| `skills/os-bug-repro` | Brings up a backend a Synapse or Xperiflow bug reproduces on, real data first: by default the reporter's project pulled from the ticket's QA environment (a Linux cloud VM sets itself up); when the pull can't run, a local Synapse on the ticket's live internal environment (`synapse-live-env`); else the Docker Xperiflow stack with a sim, else Synapse's hermetic fake. Takes the before and after screenshots of a UI bug with os-test-ui's harness, and has os-test-ui verify the PR |
| `extensions/base/diagnosing-bugs` | Sends `fix-bug` step 2 for a Synapse or Xperiflow bug through `os-bug-repro` |
| `skills/xpf-cloud-pull` | A pointer: the pull is code in the xperiflow repo (`environment/cloud_sync/`), so this finds the xperiflow checkout and follows its own `.claude/skills/xpf-cloud-pull/SKILL.md`, adding Kyber's QA-only, ask-before-firewall and Windows-only limits |
| `skills/synapse-live-env` | Points a local Synapse checkout at an internal environment's live XperiFlow backend and OIS (`aistage-ais1`, `wandb1-ais3`) from a committed map with no secrets: writes and restores `.env.local` and the mapping, takes the OIS client secret from a Cursor secret or Key Vault, starts Synapse without the VM's injected variables, signs in on the desktop or with a native test account, and reads the appUniqueId from the platform after sign-in |

The base doesn't fill `ui-proof` with `os-test-ui`, since most installers have no Synapse. To use it, fill the slot in `~/.kyber/config.json` (the OneStream layer fills it the same way, from its own copy):

```json
{
  "slots": {
    "ui-proof": {
      "skill": "os-test-ui",
      "when": "The change alters what a person sees in a Synapse screen or a Websmith dashboard; not docs-only, tests-only or CI-only PRs.",
      "rule": "Verifies an existing PR, so the PR opens with `UI proof: pending` first. Ask before running it. In a fix-bug run, os-bug-repro's before and after screenshots are the proof."
    }
  }
}
```

With the OneStream layer also listed, the run block warns that the layer declares `os-test-ui` and `os-bug-repro`, which Kyber ships, and Kyber's copies are used by name. The layer's `ui-proof` fill names its own copy by path and still loads it, and the layer's `diagnosing-bugs` extension wins over the base's.

## Install and update

One command installs Kyber, and the same command updates it. The repo is private, so the command fetches the install script through the GitHub CLI (`gh`), signed in with `gh auth login`. Paste it as written.

Windows (PowerShell):

```powershell
& ([scriptblock]::Create((gh api repos/bdegrieckonestream/kyber/contents/scripts/install.ps1 -H "Accept: application/vnd.github.raw" | Out-String)))
```

macOS or Linux:

```bash
gh api repos/bdegrieckonestream/kyber/contents/scripts/install.sh -H "Accept: application/vnd.github.raw" | bash
```

The script (`scripts/install.ps1` or `scripts/install.sh`):

1. Clones the repo into Cursor's local plugin folder, `%USERPROFILE%\.cursor\plugins\local\kyber` on Windows and `~/.cursor/plugins/local/kyber` elsewhere. If Kyber is already there, it runs `git pull` instead and prints the old and new version. The clone uses `gh repo clone` when `gh` is signed in, else `git clone` over HTTPS with your credential helper. It is a real clone, not a symlink: Cursor skips symlinks in that folder that point outside it.
2. Warns if a pstack plugin is in Cursor's plugin folder (`~/.cursor/plugins/cache/` holds marketplace plugins), or says it can't tell when that folder is missing. Uninstall pstack in **Customize > Plugins**, because Cursor loads both copies of a same-named skill rather than replacing one. The cache can keep an uninstalled plugin's files, so the warning may linger after you uninstall.
3. Creates `~/.kyber/config.json` if it's missing.
4. Tells you to restart Cursor (or run **Developer: Reload Window**) and run `/kyber setup`.

Without `gh`, clone first and then run the script from the clone; it sees the clone and only does steps 2 to 4:

```powershell
git clone https://github.com/bdegrieckonestream/kyber.git "$env:USERPROFILE\.cursor\plugins\local\kyber"
& "$env:USERPROFILE\.cursor\plugins\local\kyber\scripts\install.ps1"
```

```bash
git clone https://github.com/bdegrieckonestream/kyber.git ~/.cursor/plugins/local/kyber
bash ~/.cursor/plugins/local/kyber/scripts/install.sh
```

`$env:USERPROFILE` expands to your home folder by itself (for example `C:\Users\you`) inside double quotes, so paste the PowerShell lines unchanged; don't type your own path in. If PowerShell refuses to run the script file, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use the `gh api` one-liner, which isn't a file.

After restarting, open **Customize**: **kyber** should be listed among the plugins. Then:

- `/kyber setup` asks your check-in level, budget, handle and records folder. It can also add a team layer: name a layer repo such as `bdegrieckonestream/Kyber-OneStream`, and setup clones it into `~/.kyber/layers/`, runs the layer's `scripts/link_*.py` (Kyber-OneStream links your onestream-developer checkout), and adds it to `layers`.
- `/kyber setup update` (or `/kyber update`) pulls the latest Kyber and reports the old and new version. Rerunning the install command does the same.

### With plugins off: install the skills directly

When a team admin blocks plugin imports (GitHub imports and local plugins both), Cursor can still load Kyber as plain user skills. Cursor reads `~/.cursor/skills/<name>/SKILL.md` on its own, in every project, with no plugin and no admin switch involved. `scripts/install-skills.ps1` (Windows) and `scripts/install-skills.sh` (macOS, Linux) set that up:

- They keep one full clone of Kyber, in `~/.kyber/kyber` (or the clone you run the script from), and copy each `skills/<name>/` folder into `~/.cursor/skills`. They copy rather than link, because links are unreliable on Windows (they need extra rights) and Cursor's own plugin loader skips some.
- Kyber's skills read `config/`, `PRINCIPLES.md`, `extensions/` and `feedback/` through the plugin root, which was two folders above the skill. A copied skill has no such parent, so the script writes the clone's path into `.plugin-root` next to the `kyber` and `kyber-help` skills, and the router and its scripts follow it. The skills themselves are the same files as in the plugin.
- Each copied folder gets a `.kyber-managed` file. A folder in `~/.cursor/skills` without it is yours: the script skips it with a warning and never overwrites it (`-Force` or `KYBER_FORCE=1` replaces it). Folders Kyber no longer ships are removed.
- Rerunning the script pulls the clone and copies again, and so does `/kyber setup update`. To pull by hand, run `git pull --ff-only` in the clone and then the script with `-NoPull` (`--no-pull` on macOS and Linux).

Windows (PowerShell). Install `git` and sign in to GitHub with `gh auth login` (or let Git Credential Manager prompt), and have `python3` on your path:

```powershell
& ([scriptblock]::Create((gh api repos/bdegrieckonestream/kyber/contents/scripts/install-skills.ps1 -H "Accept: application/vnd.github.raw" | Out-String)))
```

Without `gh`, or to run the script from a file:

```powershell
git clone https://github.com/bdegrieckonestream/kyber.git "$env:USERPROFILE\.kyber\kyber"
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.kyber\kyber\scripts\install-skills.ps1"
```

macOS or Linux:

```bash
gh api repos/bdegrieckonestream/kyber/contents/scripts/install-skills.sh -H "Accept: application/vnd.github.raw" | bash
```

Then restart Cursor (or run **Developer: Reload Window**) and run `/kyber setup`. Kyber's skills appear in **Customize > Skills** and the `/` menu as user skills, not as a plugin. If you already cloned Kyber into `plugins/local/kyber`, delete that folder, because Cursor would load both copies if local plugins ever get enabled. The script warns about it and about a pstack plugin.

Cursor documents rules in two places only, a repo's `.cursor/rules` and the user rules in **Customize > Rules** (not files in your home folder), so the always-on rule that starts tasks through `/kyber` isn't installed for you. Without it, type `/kyber` to start a task. To add it to one repo, run the script with `-RuleRepo C:\path\to\repo` (`--rule-repo DIR` on macOS and Linux); or paste its one sentence, from `rules/kyber-start.mdc`, into **Customize > Rules** as a user rule.

Limits of this route: copied skills are yours alone, not the team's, and Cloud Agents don't see `~/.cursor/skills` unless **Sync Skills for Cloud Agents** is on and your admin allows it. `KYBER_CLONE`, `KYBER_SKILLS_DIR`, `KYBER_REPO`, `KYBER_REPO_URL` and `KYBER_HOME` change where things go; the comments at the top of each script list them. The plugin route above is unchanged, and both can't be on at once.

If `/kyber` doesn't show up after the install, check in this order:

1. **Fresh start.** Cursor lists skills when a chat starts. Fully quit it (**File > Exit**, not just closing the window), reopen it, start a **new** chat, and type `/kyber`. A chat that was open before the install never sees the skills; **Developer: Reload Window** helps only when `/` stays empty.
2. **Is it discovered?** Open **Customize > Skills** and look under **User** for `kyber` and the other copied skills. Missing there means a discovery problem (steps 3 to 5); present there but not in the `/` menu means a chat that predates the skills (step 1). A yellow warning icon only flags a limit and doesn't unload the skill.
3. **Is it where Cursor looks?** Run the script's check, which reads every copy the way Cursor's docs say it does and prints the folder:

   ```powershell
   git -C "$env:USERPROFILE\.kyber\kyber" pull --ff-only
   powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.kyber\kyber\scripts\install-skills.ps1" -Check
   ```

   The folder must be `%USERPROFILE%\.cursor\skills` with one folder per skill, each holding `SKILL.md`. On macOS and Linux, `bash scripts/install-skills.sh --check`.
4. **Which window?** Cursor reads user skills from the machine the agent runs on. A window on a WSL folder, a Remote SSH window and Cloud Agents all read their own home folder, not `C:\Users\<you>\.cursor\skills`. Run the script inside WSL (or the remote machine) as well, or put the skills in the repo's `.cursor/skills`.
5. **Settings.** **Settings > Rules, Skills, Subagents > Include third-party Plugins, Skills, and other configs** turns off Cursor's reads of the Claude and Codex folders (`~/.claude/skills`, `~/.codex/skills`), and Cursor staff have said it covers `.agents` too; it doesn't affect `~/.cursor/skills`. Cursor documents no admin switch for personal skills (Allow Local Plugin Imports is a plugin setting), but a managed policy file such as `.cursor/mdm.json` could apply one; the Output panel's Cursor channel may show it.
6. **Another folder.** `~/.agents/skills` is also a user folder Cursor reads. To test it, set `KYBER_SKILLS_DIR` to it, rerun the script, and delete the copies in `~/.cursor/skills` (Cursor lists a skill found in two folders twice). If the toggle in step 5 is off, this folder may be skipped too.

### Cloud Agents with synced skills

**Settings > Skills > Sync** copies your user skills to Cloud Agents. Two things don't come along: your plugin clone, and your `~/.kyber/config.json`. Kyber covers both, and a cloud run is never blocked for lack of either.

**The plugin root.** The copies of `kyber` and `kyber-help` carry a `.plugin-root` file naming a folder on your machine (`C:\Users\you\.kyber\kyber`), which the VM doesn't have. On a cloud VM Kyber finds its root again with no action from you:

1. `KYBER_CLONE`, when you set it to a Kyber checkout;
2. a Kyber checkout in the workspace (the folder you're working in or a parent of it, else a repo under `/agent/repos`);
3. `~/.kyber/kyber` on the VM, when it's already there;
4. otherwise `git clone --depth 1 https://github.com/bdegrieckonestream/Kyber.git ~/.kyber/kyber` (plain `git`, then `gh`, then a `GH_TOKEN` or `GITHUB_TOKEN` in the environment; the repo is private, so the VM's GitHub access must reach it).

When all of that fails, the script stops with a message naming those options. `python3 skills/kyber/scripts/kyber_config.py where` prints the root it chose, whether the run is on a cloud VM (a `CLOUD_AGENT_*` variable, or `/agent/repos`; `KYBER_CLOUD=1` or `0` forces it), and the config files in force.

**Your setup.** Config files are read in this order, and later ones win key by key:

1. `~/.kyber/config.json`, when the machine has one (a local run reads this, plus a repo's `.kyber/config.json` when its repo has one, and nothing else);
2. your **config repo**: `config.json` at the root of a private repo, cloned to `~/.kyber/config-repo` on a cloud VM (or anywhere `KYBER_CONFIG_REPO` is set). It's named by the `KYBER_CONFIG_REPO` secret or environment variable (`owner/name`, a URL), else by a `.config-repo` file in the synced `kyber` skill, else it is `<your GitHub login>/kyber-config`;
3. the workspace repo's `.kyber/config.json`, committed with the code.

A config repo or repo file that can't be read, or that breaks the schema, is skipped with a warning, never a stop. When none of the three exists on a cloud VM, Kyber says so once and runs `/kyber setup` in that session, then writes your answers to `.kyber/config.json` in the repo, so you answer once.

**Publish your local setup.** After `/kyber setup`, it offers to export. By hand:

```bash
# commit your settings to one repo
python3 ~/.kyber/kyber/skills/kyber/scripts/kyber_config.py export --repo-dir <repo folder>
# or keep them in your private config repo: commits locally; add --create to make the repo, --push to push
python3 ~/.kyber/kyber/skills/kyber/scripts/kyber_config.py export --config-repo <you>/kyber-config --create --push
```

Nothing leaves your machine without `--push`.

**Models differ in the cloud.** A role can list fallbacks, `{"prefer": ["claude-sonnet-5-5-high", "auto"]}` (`/kyber setup` offers a second choice per role): the first model the session offers is used. When none is offered, the role runs on the parent chat model and the run says so. A model that's missing never blocks a run.

To pick this up, rerun `install-skills`, sync the skills again, and start a new cloud chat: the sync copies the skill folders, scripts included, so a VM keeps running the old scripts until you do. Rerunning `install-skills` keeps the `.config-repo` file.

## Configuration

`config/defaults.json` ships the defaults. `config/schema.json` describes the shape. Per-user overrides live outside the repo in `~/.kyber/config.json` (or `$KYBER_HOME/config.json`; on Cloud Agents also your config repo and the repo's `.kyber/config.json`, see above) and merge over the defaults: objects key by key, while lists and values replace. `/kyber setup` writes that file; `python3 skills/kyber/scripts/kyber_config.py resolve` prints what a run will use.

| Key | Default | Meaning |
| --- | --- | --- |
| `checkins` | `moderate` | Where the router pauses: `heavy` at every checkpoint, `moderate` at requirements, spec and PR, `none` never |
| `disabled.skills`, `disabled.playbooks` | empty | Names the router skips. They stay installed |
| `handle` | unset | Your handle, the author on your feedback entries |
| `layers` | unset | Team layers, first wins: each a folder holding `kyber-layer.json` or a repo with it in `kyber/` |
| `records` | unset (`~/.kyber/records`) | Folder for `feedback/` and `usage/` |
| `slots` | unset | Your slot fills; they win over every layer's |
| `pr.draft` | off | Open PRs as drafts and leave them draft |
| `git.baseBranch` | unset (the repo's default branch) | Branch runs start from and PRs target |
| `models.budget` | `large` | Reasoning budget: `large` (xhigh), `medium` (high), `small` (medium). Lowers each default role's effort by 0, 1 or 2 steps; roles you set yourself are used as written |
| `models.roles` | pstack's role defaults | Model per role: a slug, or `{"prefer": [slug, ...]}` for ordered fallbacks (the first the session offers wins; none means `inherit-parent`, with a warning). `inherit-parent` or `auto` runs the role on the parent chat model. Panel roles take a list of these |
| `models.blocked` | empty | Glob patterns removed from every role. A role left empty runs on the parent model |

A `schemaVersion` change is a plugin major version bump.

## CI

`.github/workflows/ci.yml` checks that `config/schema.json` is a valid JSON Schema, `config/defaults.json` matches it, the schema rejects a bad value, `.cursor-plugin/plugin.json` matches Cursor's plugin manifest schema, and `CHANGELOG.md` has a section for the manifest version. It also runs these gates:

| Script | Fails when |
| --- | --- |
| `scripts/check_items.py` | A `SKILL.md`, `PLAYBOOK.md` or extension `SKILL.md` lacks frontmatter `name` (equal to its folder), `description`, or `metadata` with a quoted `kyber-version`, a known `origin` (`pstack`, `matt` or `kyber`; kyber's metadata keys must be strings; other upstream keys are left as written), and, unless `origin` is `kyber`, `upstream-repo`, `upstream-path` and a full `upstream-commit` SHA. An extension must live in `extensions/base/`, with `metadata.extends` equal to its folder, naming a skill in `skills/`, and `origin: kyber`. A `metadata.deprecated` tag must read `"YYYY-MM-DD: <reason>"`. A skill breaks Cursor's limits: a `name` over 64 characters, a `description` over 1024, or a body over 4,500 estimated tokens (4 characters each; Cursor's Customize > Skills shows a "Too long" badge at about 5,000). Also fails on flat `playbooks/<name>.md` files, and on a playbook name used by two routers |
| `scripts/check_versions.py` (pull requests) | A changed item keeps its `kyber-version`; `plugin.json` is not bumped by the required level; `CHANGELOG.md` has no section for the new version or no line per changed item; a playbook's body changed but its `description` did not, and its CHANGELOG line doesn't say `description still accurate` (upstream re-syncs, which change `upstream-commit`, are exempt) |
| `scripts/check_records.py` | A `feedback/` entry breaks the format in `feedback/README.md` (name, frontmatter, the fields its category needs, sections, a `principle` listed in `PRINCIPLES.md`), a `usage/` file breaks the table in `usage/README.md`, or (with `--base`, on pull requests) a usage file lost or changed lines it had at the base |
| `scripts/check_playbooks.py` | A playbook or its `local-addendum.md` hands skill selection to a person ("ask the user which skill", "let the user choose", "offer the options"), or uses a checkpoint tag other than `[checkpoint: requirements|design|spec|build|verify|pr]` |

Every pull request bumps `plugin.json` and adds a `CHANGELOG.md` section, unless it only touches `feedback/` and `usage/`. The required level is the highest of: major for a change under a router skill (`kyber`, or the skill folder holding `playbooks/`) or a `schemaVersion` change; minor for an added, removed or changed playbook, an added or removed skill or extension, or another schema change; patch for a changed skill or extension, or any other file. Below `1.0.0`, a minor bump satisfies a major requirement. A changelog line names the item and its new version, for example:

```markdown
## 0.4.0

- playbook `feature` v1 → v2: Verify step calls the repo verification skill.
- skill `grilling` v1: added.
- skill `ask-matt` removed: folded into grilling.
- extension `base/tdd` v1 → v2: the RED review gate names the acceptance criteria.
```

Run the same checks locally:

```bash
pip install -r requirements-dev.txt
check-jsonschema --check-metaschema config/schema.json
check-jsonschema --schemafile config/schema.json config/defaults.json
check-jsonschema --check-metaschema config/layer.schema.json
python -m pytest tests/
python scripts/check_items.py
python scripts/check_playbooks.py
python scripts/check_records.py
python scripts/check_versions.py --base origin/main   # after committing
```

`tests/test_install.py` runs `scripts/install.sh` and `scripts/install.ps1` against a local repo in a throwaway home folder (`install.ps1` only where `pwsh` is installed; CI checks that it is) and tests `kyber_install.py`'s `update` and `add-layer`. `tests/fixtures/base/` is a small valid plugin tree; each folder under `tests/fixtures/items`, `playbooks` and `versions` overlays it with one broken (`fail-*`, errors listed in `expect.txt`) or fixed (`pass-*`) change.

## Licenses

kyber vendors MIT-licensed work. The notices are in `licenses/`:

- `licenses/pstack-MIT.txt`: pstack, Copyright (c) 2026 Lauren Tan. `kyber-help` is adapted from pstack's `poteto-help`
- `licenses/mattpocock-MIT.txt`: Matt Pocock's skills, Copyright (c) 2026 Matt Pocock. Identical to the `LICENSE` of `mattpocock/skills` at the pinned commit; it covers `codebase-design`, `code-review`, `domain-modeling`, `grilling`, `grill-with-docs`, `implement`, `implement-spec`, `improve-codebase-architecture`, `pr`, `tdd`, `to-spec` and `to-tickets`, plus the flow map `kyber-help` adapts from `ask-matt`
