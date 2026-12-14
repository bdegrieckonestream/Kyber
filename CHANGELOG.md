# Changelog

One section per plugin release, one line per item bump. Plugin versions follow SemVer: major for a router or `config/schema.json` `schemaVersion` change, minor for a new or changed playbook or a new skill, patch for small skill fixes.

## 0.6.0

Phase 9: a next-step helper, the team docs standard, the opt-in DesignFlow pair, `core-design-patterns` for team Python repos, and Ben's keepers. No vendored file changes; every customization is an extension skill.

- skill `kyber-help` v1: added. `/kyber-help` says what to do next and picks the playbook, skill or principle for a situation, then hands back one prompt without starting the work. Built on pstack `poteto-help` (situation map, frontmatter fallback for skills missing from its table, one batched question when the need is unclear), plus `ask-matt`'s idea-to-merged flow map, a repo-state check, and `ketchup`'s list of what waits on Ben. Respects the run block: disabled playbooks and skills are never offered. `scripts/kyber_state.py` (standard library only) reads the branch, worklog sessions, the newest spec and `XXXX-tickets.json` (frontier, skipped, blocked, cycles; `--done` for tickets Jira says are Done) and unfinished Kyber runs for the repo, and names the stage.
- skill `core-design-patterns` v1: added, vendored verbatim from `DataSenseSoftware/onestream-developer@b4c5cc9`.
- skill `core-designflow-structure` v1: added, vendored verbatim from `DataSenseSoftware/onestream-developer@b4c5cc9`. Opt-in.
- skill `core-designflow-juval-lowy-critic` v1: added, vendored verbatim from `DataSenseSoftware/onestream-developer@b4c5cc9`. Opt-in.
- skill `os-react-rollover` v1: added, personal, ported from `ben-datasense-workflows@609e2b8`. Setup, feedback and the stage 6 review step now point at Kyber instead of ben-datasense-workflows.
- skill `os-guide-triage` v1: added, personal, ported from `ben-datasense-workflows@609e2b8` unchanged apart from metadata.
- skill `fix-xperiflow` v1: added, personal, ported from `ben-datasense-workflows@609e2b8` unchanged apart from metadata.
- skill `sync-repos` v1: added, personal, ported from `ben-datasense-workflows@609e2b8`. The script and test commands use the skill's own folder.
- extension `kyber/technical-writing` v1: added. onestream-developer's `core-docs-write`, `core-docs-review` and `core-docs-structure` on top of pstack's standard: "people, not users", American spelling, the `docs/` folder per Diátaxis mode, protected `docs/contributing/`, README and CONTRIBUTING shape, and the doc review procedure (numbered issues; on a PR, one `COMMENT` review with no summary body, posted after Ben confirms). `technical-writing` wins on tone; the Metabase and `yarn prettier` leftovers are dropped. Those three osdev skills are not shipped.
- extension `kyber/core-design-patterns` v1: added. Applies the skill only in a team Python repo (Python package root plus onestream-developer's architecture rules or skills in the repo), where the repo's rules win over `codebase-design` and the subtract-first principles; elsewhere it's skipped for those, unless Ben names it.
- extension `kyber/core-designflow-structure` v1: added. Runs only when Ben asks for a DesignFlow or the work is in a `designflows/<name>/` folder; a playbook's design step uses `architect`.
- extension `kyber/core-designflow-juval-lowy-critic` v1: added. Reviews DesignFlow artifacts only, on request; maps the critic's `core-al-agents-worklog` reference to the `domain-modeling` extension's worklog rules.
- `rules/kyber-scoped-skills.mdc`: always-applied rule that sends the three onestream-developer skills through their extension's gate outside `/kyber` too.
- `tests/test_kyber_state.py`: stage, frontier, cycle, open-run and CLI tests for `kyber_state.py`.
- `README.md`: `/kyber-help`, the new extensions, opt-in and repo-scoped skills, personal skills, and license notes.

## 0.5.0

Run records and feedback capture (phase 4). Kyber's own router files carry the wiring; no vendored file changes.

- skill `kyber` v1 → v2: every run keeps a run record (step start, end and retries, checkpoint outcomes, skills and extensions used) through `scripts/kyber_run.py`, and `finish` appends a usage line and prints the record as Markdown for the PR. Each checkpoint is recorded as `approved`, `changed`, `rejected` or `passed`; the pr stop asks one "anything to change about how this run went?" question. `/kyber feedback <note>` writes a feedback entry with a category, severity, and the fields the category needs. Agents (router and workers, via `worker.md`) self-report slow steps and bottlenecks on their own judgment, with no fixed time limit, folding repeats into existing entries; self-reports never stop a run.
- `skills/kyber/scripts/kyber_run.py`: `start`, `use`, `step`, `checkpoint`, `finish`, `show`, `feedback`, `update`. Run records live in `~/.kyber/runs/`; usage and feedback go to the plugin clone's `usage/` and `feedback/`, else `~/.kyber/records/`. Standard library only.
- `skills/kyber/scripts/kyber_records.py`: the feedback entry and usage line formats and their validation, shared by the writer and CI.
- `feedback/`: README with the format (fixed categories, catch stage vs earliest possible catch stage, the slow-things shape of cost, measured or suspected cause, fix target and expected savings), seeded with 43 entries converted from Ben's ADLC `SLOW-THINGS.md` (items 1 to 36) and `FEEDBACK.md` (F-001 to F-007).
- `usage/`: README with the monthly append-only table format. No usage lines yet.
- `scripts/check_records.py`: CI checks every feedback entry and usage file, and on pull requests that usage files only grow.
- `scripts/check_versions.py`: a change that touches only `feedback/` and `usage/` needs no plugin bump or CHANGELOG section.
- `AGENTS.md`: glossary adds Run record.

## 0.4.0

The `/kyber` router (phase 3). It runs on `poteto-mode` without editing it: Kyber's rules sit on top and win where they differ.

- skill `kyber` v1: added (router). `/kyber <task>` resolves the config, loads `poteto-mode`, routes past disabled playbooks and skills, tags each step with a checkpoint and stops only where the check-in level says, with one batched form per stop. Evidence before claims goes on every `verify` step. Hard limits hold at every level: no merges, no pushes to the default branch, and a stop before any write outside the repo. Vendored `playbooks/<name>.md` paths map to `playbooks/<name>/PLAYBOOK.md`. The resolved roles stand in for `pstack-models.mdc` and travel into every kickoff with `skills/kyber/worker.md`, and subagents run as `generalPurpose` because Kyber ships no `poteto-agent`. `/kyber setup` detects model slugs, validates the merged config, asks check-in level, budget and handle in one form, and writes only non-default keys to `~/.kyber/config.json`.
- `skills/kyber/scripts/kyber_config.py`: merges `config/defaults.json` with `~/.kyber/config.json`, validates against the schema, applies `models.budget` (to default roles only) and `models.blocked`, checks slugs against the session's models, and resolves extensions personal, then team, then base. Standard library only.
- playbook `babysit` v1 → v2: the `../references/bugbot-triage.md` link becomes `../../references/bugbot-triage.md`, since the playbook moved one folder deeper. Description still accurate.
- extension `kyber/domain-modeling` v1 → v2: `origin: kyber`.
- extension `kyber/grill-with-docs` v1 → v2: `origin: kyber`.
- extension `kyber/pr` v1 → v2: `origin: kyber`.
- extension `kyber/to-spec` v1 → v2: `origin: kyber`.
- extension `kyber/to-tickets` v1 → v2: `origin: kyber`.
- extension `bdegrieck/kyber` v1: added. Branch names: `bdegrieck/{TICKET}_{slug}` locally, `cursor/{TICKET}_{slug}` in the cloud.
- `rules/kyber-start.mdc`: always-applied session-start nudge to start tasks with `/kyber`. `plugin.json` names `skills` and `rules`.
- `config/defaults.json`: `checkins` defaults to `moderate` (decision 4).
- `config/schema.json`: new `handle` key, the person whose `extensions/<handle>/` win over the team's; `kyber` is refused.
- `scripts/check_items.py`, `check_versions.py`, `kyber_items.py`: new `kyber` origin for items written here for the team. `extensions/<owner>/<base>/SKILL.md` are items: `metadata.extends` must name the base skill, team extensions use `origin: kyber` and personal ones `origin: personal`, and changelog lines name them as ``extension `<owner>/<base>` ``. A change to the `kyber` skill counts as a router change.

## 0.3.0

Matt Pocock's skills, vendored verbatim from `mattpocock/skills@26fa27ad68141638ee4bc87a99b37dbca79a13da`. Only the frontmatter `metadata` gains kyber's provenance keys; every other file is byte-identical to upstream.

- skill `codebase-design` v1: added.
- skill `code-review` v1: added.
- skill `domain-modeling` v1: added.
- skill `grilling` v1: added.
- skill `grill-with-docs` v1: added.
- skill `implement` v1: added.
- skill `implement-spec` v1: added.
- skill `improve-codebase-architecture` v1: added.
- skill `pr` v1: added.
- skill `tdd` v1: added. Matt's `tdd` takes the name; pstack's `tdd` is not shipped.
- skill `to-spec` v1: added.
- skill `to-tickets` v1: added.
- Team extension skills under `extensions/kyber/<base-skill>/SKILL.md`, each naming its base skill, using it unchanged and adding rules that take precedence: `pr` (draft PRs, the repo's PR template as the body, the offline PR validator in `scripts/`, the `os-test-ui` question for UI PRs), `domain-modeling` (glossary location, worklog, ADR format and index, linking rules), `grill-with-docs` (grill recorded in a worklog session, then promoted through the `domain-modeling` extension), `to-spec` (spec in the session's `docs/worklog/.../designs/`), `to-tickets` (publish to Jira through the `jira-batch-publish` add-on).
- `scripts/check_items.py`: only kyber's own metadata keys must be strings, so upstream metadata such as `pr`'s nested `credits` map stays as written.

## 0.2.0

- Vendor pstack verbatim from `cursor/plugins@69cc683`: the `poteto-mode` router with all 22 playbooks, and the skills the playbooks and router use. Text is unchanged apart from the added frontmatter `metadata` (and `name`/`description` on playbooks, which have none upstream). Upstream flat `playbooks/<name>.md` files move to `playbooks/<name>/PLAYBOOK.md`.
- `scripts/check_versions.py`: a playbook whose body changed but whose `description` did not needs `description still accurate` in its CHANGELOG line. Changes that move `upstream-commit` (upstream re-syncs) are exempt.
- `config/defaults.json`: `disabled.playbooks` lists `autopilot-stack` and `autopilot-full`; `disabled.skills` lists `typescript-best-practices`.
- Not vendored: pstack `tdd` (Kyber ships Matt Pocock's `tdd`), `setup-pstack` and the verification-skill generators it offers (Kyber's `config/defaults.json` holds the model roles), and the `poteto-agent` subagent definition.
- skill `poteto-mode` v1: added (router).
- playbook `authoring-a-skill` v1: added.
- playbook `autonomous-run` v1: added.
- playbook `autopilot-full` v1: added.
- playbook `autopilot-stack` v1: added.
- playbook `babysit` v1: added.
- playbook `bug-fix` v1: added.
- playbook `eval` v1: added.
- playbook `feature` v1: added.
- playbook `hillclimb` v1: added.
- playbook `investigation` v1: added.
- playbook `multi-phase-plan` v1: added.
- playbook `opening-a-pr` v1: added.
- playbook `pause-safely` v1: added.
- playbook `perf-issue` v1: added.
- playbook `prototype` v1: added.
- playbook `refactoring` v1: added.
- playbook `runtime-forensics` v1: added.
- playbook `session-pickup` v1: added.
- playbook `shipping` v1: added.
- playbook `trace-forensics` v1: added.
- playbook `visual-parity` v1: added.
- playbook `worktree-cleanup` v1: added.
- skill `architect` v1: added.
- skill `arena` v1: added.
- skill `benchmark-checklist` v1: added.
- skill `bro` v1: added.
- skill `figure-it-out` v1: added.
- skill `in-your-own-words` v1: added.
- skill `interrogate` v1: added.
- skill `ketchup` v1: added.
- skill `no-comments` v1: added.
- skill `principle-attack-the-premise` v1: added.
- skill `principle-boundary-discipline` v1: added.
- skill `principle-build-the-lever` v1: added.
- skill `principle-encode-lessons-in-structure` v1: added.
- skill `principle-exhaust-the-design-space` v1: added.
- skill `principle-experience-first` v1: added.
- skill `principle-explain-the-number` v1: added.
- skill `principle-fix-root-causes` v1: added.
- skill `principle-foundational-thinking` v1: added.
- skill `principle-guard-the-context-window` v1: added.
- skill `principle-laziness-protocol` v1: added.
- skill `principle-make-operations-idempotent` v1: added.
- skill `principle-migrate-callers-then-delete-legacy-apis` v1: added.
- skill `principle-minimize-reader-load` v1: added.
- skill `principle-model-the-domain` v1: added.
- skill `principle-never-block-on-the-human` v1: added.
- skill `principle-outcome-oriented-execution` v1: added.
- skill `principle-prove-it-works` v1: added.
- skill `principle-redesign-from-first-principles` v1: added.
- skill `principle-separate-before-serializing-shared-state` v1: added.
- skill `principle-sequence-verifiable-units` v1: added.
- skill `principle-subtract-before-you-add` v1: added.
- skill `principle-test-behavior-not-implementation` v1: added.
- skill `principle-type-system-discipline` v1: added.
- skill `show-me-your-work` v1: added.
- skill `swarm` v1: added.
- skill `technical-writing` v1: added.
- skill `typescript-best-practices` v1: added.
- skill `unslop` v1: added.
- skill `why` v1: added.

## 0.1.2

- Design docs: the phase-plan grill worklog (`docs/worklog/2026-12-11-kyber-phase-plan/`), ADR-0001 to ADR-0005 (Proposed) in `docs/adr/`, and the domain glossary in `AGENTS.md`. No skills or playbooks yet.

## 0.1.1

- CI gates: `scripts/check_items.py` (origin metadata on every skill and playbook), `scripts/check_versions.py` (item `kyber-version` bump, plugin SemVer level and CHANGELOG section against the PR base), `scripts/check_playbooks.py` (no human branching, known checkpoint tags), with fixture tests in `tests/`. No skills or playbooks yet.

## 0.1.0

- Scaffold: plugin manifest, `config/defaults.json` and `config/schema.json` (schemaVersion 1), MIT notices for pstack and Matt Pocock's skills, CI that validates the manifest and the defaults. No skills or playbooks yet.
