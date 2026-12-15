# Architecture Decision Records

| # | Title | Status | Date | Summary |
|---|-------|--------|------|---------|
| [0001](0001-extension-skills-only-customization.md) | Extension skills are the only way to customize a vendored skill | Proposed; amended by ADR-0006 | 2026-12-14 | Team and personal rules compose on an untouched base skill; the router picks personal over team layers over base |
| [0002](0002-vendor-upstream-verbatim-with-pins.md) | Vendor upstream skills verbatim with provenance pins | Proposed | 2026-12-14 | pstack and Matt skills copied unedited at pinned commits; unwanted items disabled, not deleted |
| [0003](0003-feedback-and-usage-in-kyber-repo.md) | Feedback and usage records live in the Kyber repo | Proposed; amended by ADR-0006 | 2026-12-14 | `feedback/` and `usage/` in the repo so local and cloud runs both reach them; changes only via the retro |
| [0004](0004-repo-rules-first.md) | Repo rules first; Kyber ships no language or style skills | Proposed | 2026-12-14 | Each repo's lint and rules files are the standard; gaps are fixed in the repo |
| [0005](0005-one-build-playbook-on-implement-spec.md) | One build playbook, based on `implement-spec` | Proposed | 2026-12-14 | pstack's verification, decision trail and PR shapes added by extension; autopilot playbooks disabled |
| [0006](0006-generic-base-with-team-and-personal-layers.md) | Kyber is a generic base; team and personal content live in layers | Proposed | 2026-12-14 | Extension search path personal, team layers, base; slots; `pr.draft` and `git.baseBranch`; records in `~/.kyber/records`. Supersedes grill decisions 1 and 6 |
| [0007](0007-opt-in-fail-closed-drive-to-green.md) | Post-PR follow-up is an opt-in, fail-closed skill, not a playbook step | Proposed | 2026-12-15 | `drive-to-green` runs only when asked; UNKNOWN not 0, CI only on drafts, auto-fix only typos, lint and clear bugs, never merge. `open-pr` stays no-babysit. Amends phase-plan decision 74 |
| [0008](0008-post-pr-tools-readiness-is-reported-never-stored.md) | Setup reports post-PR tool readiness and never stores secrets | Proposed | 2026-12-15 | `gh auth status`, CircleCI MCP or `gh pr checks`, `GH_TOKEN` on cloud: reported only, never blocks, no secret stored or printed |
