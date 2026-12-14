# Architecture Decision Records

| # | Title | Status | Date | Summary |
|---|-------|--------|------|---------|
| [0001](0001-extension-skills-only-customization.md) | Extension skills are the only way to customize a vendored skill | Proposed | 2026-12-14 | Team and personal rules compose on an untouched base skill; the router picks personal over team over base |
| [0002](0002-vendor-upstream-verbatim-with-pins.md) | Vendor upstream skills verbatim with provenance pins | Proposed | 2026-12-14 | pstack and Matt skills copied unedited at pinned commits; unwanted items disabled, not deleted |
| [0003](0003-feedback-and-usage-in-kyber-repo.md) | Feedback and usage records live in the Kyber repo | Proposed | 2026-12-14 | `feedback/` and `usage/` in the repo so local and cloud runs both reach them; changes only via the retro |
| [0004](0004-repo-rules-first.md) | Repo rules first; Kyber ships no language or style skills | Proposed | 2026-12-14 | Each repo's lint and rules files are the standard; gaps are fixed in the repo |
| [0005](0005-one-build-playbook-on-implement-spec.md) | One build playbook, based on `implement-spec` | Proposed | 2026-12-14 | pstack's verification, decision trail and PR shapes added by extension; autopilot playbooks disabled |
