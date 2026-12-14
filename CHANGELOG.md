# Changelog

One section per plugin release, one line per item bump. Plugin versions follow SemVer: major for a router or `config/schema.json` `schemaVersion` change, minor for a new or changed playbook or a new skill, patch for small skill fixes.

## 0.2.0

- Vendor pstack from `cursor/plugins` at `69cc6836c79e0fe9ec02748f638d76b2caf0f554` (pstack 0.15.51), content unchanged. Each `SKILL.md` and `PLAYBOOK.md` gains frontmatter `metadata` (`kyber-version: "1"`, `origin: pstack`, `upstream-repo`, `upstream-path`, `upstream-commit`). Upstream playbooks had no frontmatter, so each gains `name` and a `description` copied from the pstack README's playbook table, and moves from `playbooks/<name>.md` to `playbooks/<name>/PLAYBOOK.md`. `agents/poteto-agent.md`, `agents/comment-sicko.md` and `docs/harness/claude-code.md` are copied byte for byte. `automations/benny`, the pstack guide and README are not copied.
- `scripts/check_vendored.py` and a CI step: every v1 item with an upstream origin must match its upstream copy at the pinned commit apart from kyber metadata and the playbook move.
- skill `architect` v1: added from pstack.
- skill `arena` v1: added from pstack.
- skill `automate-me` v1: added from pstack.
- skill `benchmark-checklist` v1: added from pstack.
- skill `blast-radius` v1: added from pstack.
- skill `bro` v1: added from pstack.
- skill `correct` v1: added from pstack.
- skill `create-formal-verification-skill` v1: added from pstack.
- skill `create-verification-skill` v1: added from pstack.
- skill `figure-it-out` v1: added from pstack.
- skill `how` v1: added from pstack.
- skill `in-your-own-words` v1: added from pstack.
- skill `interrogate` v1: added from pstack.
- skill `ketchup` v1: added from pstack.
- skill `ketchup-video` v1: added from pstack.
- skill `maintain-formal-verification-skill` v1: added from pstack.
- skill `maintain-verification-skill` v1: added from pstack.
- skill `make-bot-ui` v1: added from pstack.
- skill `no-comments` v1: added from pstack.
- skill `no-prose` v1: added from pstack.
- skill `poteto-help` v1: added from pstack.
- skill `poteto-mode` v1: added from pstack.
- skill `principle-attack-the-premise` v1: added from pstack.
- skill `principle-boundary-discipline` v1: added from pstack.
- skill `principle-build-the-lever` v1: added from pstack.
- skill `principle-encode-lessons-in-structure` v1: added from pstack.
- skill `principle-exhaust-the-design-space` v1: added from pstack.
- skill `principle-experience-first` v1: added from pstack.
- skill `principle-explain-the-number` v1: added from pstack.
- skill `principle-fix-root-causes` v1: added from pstack.
- skill `principle-foundational-thinking` v1: added from pstack.
- skill `principle-guard-the-context-window` v1: added from pstack.
- skill `principle-laziness-protocol` v1: added from pstack.
- skill `principle-make-operations-idempotent` v1: added from pstack.
- skill `principle-migrate-callers-then-delete-legacy-apis` v1: added from pstack.
- skill `principle-minimize-reader-load` v1: added from pstack.
- skill `principle-model-the-domain` v1: added from pstack.
- skill `principle-never-block-on-the-human` v1: added from pstack.
- skill `principle-outcome-oriented-execution` v1: added from pstack.
- skill `principle-prove-it-works` v1: added from pstack.
- skill `principle-redesign-from-first-principles` v1: added from pstack.
- skill `principle-separate-before-serializing-shared-state` v1: added from pstack.
- skill `principle-sequence-verifiable-units` v1: added from pstack.
- skill `principle-subtract-before-you-add` v1: added from pstack.
- skill `principle-test-behavior-not-implementation` v1: added from pstack.
- skill `principle-type-system-discipline` v1: added from pstack.
- skill `recall` v1: added from pstack.
- skill `reflect` v1: added from pstack.
- skill `reframe` v1: added from pstack.
- skill `setup-pstack` v1: added from pstack.
- skill `sharpen` v1: added from pstack.
- skill `show-me-your-work` v1: added from pstack.
- skill `statechart` v1: added from pstack.
- skill `swarm` v1: added from pstack.
- skill `tdd` v1: added from pstack.
- skill `teach` v1: added from pstack.
- skill `technical-writing` v1: added from pstack.
- skill `typescript-best-practices` v1: added from pstack.
- skill `unslop` v1: added from pstack.
- skill `why` v1: added from pstack.
- playbook `authoring-a-skill` v1: added from pstack.
- playbook `autonomous-run` v1: added from pstack.
- playbook `autopilot-full` v1: added from pstack.
- playbook `autopilot-stack` v1: added from pstack.
- playbook `babysit` v1: added from pstack.
- playbook `bug-fix` v1: added from pstack.
- playbook `eval` v1: added from pstack.
- playbook `feature` v1: added from pstack.
- playbook `hillclimb` v1: added from pstack.
- playbook `investigation` v1: added from pstack.
- playbook `multi-phase-plan` v1: added from pstack.
- playbook `opening-a-pr` v1: added from pstack.
- playbook `pause-safely` v1: added from pstack.
- playbook `perf-issue` v1: added from pstack.
- playbook `prototype` v1: added from pstack.
- playbook `refactoring` v1: added from pstack.
- playbook `runtime-forensics` v1: added from pstack.
- playbook `session-pickup` v1: added from pstack.
- playbook `shipping` v1: added from pstack.
- playbook `trace-forensics` v1: added from pstack.
- playbook `visual-parity` v1: added from pstack.
- playbook `worktree-cleanup` v1: added from pstack.

## 0.1.1

- CI gates: `scripts/check_items.py` (origin metadata on every skill and playbook), `scripts/check_versions.py` (item `kyber-version` bump, plugin SemVer level and CHANGELOG section against the PR base), `scripts/check_playbooks.py` (no human branching, known checkpoint tags), with fixture tests in `tests/`. No skills or playbooks yet.

## 0.1.0

- Scaffold: plugin manifest, `config/defaults.json` and `config/schema.json` (schemaVersion 1), MIT notices for pstack and Matt Pocock's skills, CI that validates the manifest and the defaults. No skills or playbooks yet.
