# Changelog

One section per plugin release, one line per item bump. Plugin versions follow SemVer: major for a router or `config/schema.json` `schemaVersion` change, minor for a new or changed playbook or a new skill, patch for small skill fixes.

## 0.1.2

- Design docs: the phase-plan grill worklog (`docs/worklog/2026-12-11-kyber-phase-plan/`), ADR-0001 to ADR-0005 (Proposed) in `docs/adr/`, and the domain glossary in `AGENTS.md`. No skills or playbooks yet.

## 0.1.1

- CI gates: `scripts/check_items.py` (origin metadata on every skill and playbook), `scripts/check_versions.py` (item `kyber-version` bump, plugin SemVer level and CHANGELOG section against the PR base), `scripts/check_playbooks.py` (no human branching, known checkpoint tags), with fixture tests in `tests/`. No skills or playbooks yet.

## 0.1.0

- Scaffold: plugin manifest, `config/defaults.json` and `config/schema.json` (schemaVersion 1), MIT notices for pstack and Matt Pocock's skills, CI that validates the manifest and the defaults. No skills or playbooks yet.
