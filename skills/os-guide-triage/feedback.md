# Feedback on os-guide-triage

Problems with the skill or its setup, from every run, so they reach the maintainer. Findings about a guide stay in that run's packet.

## How to add feedback

At the end of a run, the agent appends one row per hiccup with the skill, and you can add your own: a missing input, a script failure, a rule that did not fit a finding, a path that did not exist.

- **Date:** the day of the run.
- **From:** your name and the solution (`Ben, XAT`).
- **Feedback:** what happened, what you expected, and what got you past it.
- **Addressed / Addressed in:** leave `Open` and empty. The maintainer fills them in with the date and commit, or `Not needed` and the reason.

## Items

| Date | From | Feedback | Addressed | Addressed in |
| --- | --- | --- | --- | --- |
| 2026-10-27 | Ben, XAT | Step 1 stopped the run: the guide supplied was `XAT_PV9.3.0_SV2.5.0_Guide.pdf`, Sage audited SV2.6.0. The title page prints the version as `PV9.3.0 SV250` (no dots), so `guide_text.py find "SV2.5.0"` returns NOT FOUND; read page 1 of `pages.jsonl` to pin the version instead. Checking for "Operator" (absent) confirmed the mismatch. | Open | |
| 2026-10-27 | Ben, XAT | The developer chose to triage against the mismatched guide. The skill has no rule for that, so this run used one: a claim present in other words is `quote_status: found-reworded` with Sage's text in `sage_text`; a claim absent from the pinned guide is `not-found` with a `reason`. 3 of 46 (W5, T2, T5, all Operator) were absent. Worth adding as an explicit option in step 1. | Open | |
| 2026-10-27 | Ben, XAT | The local XAT checkout was on the SV250 release branch while Sage tested SV260. Evidence came from a detached worktree of `origin/release/XAT-SV260-XPFv4.4.0-PV930` and xperiflow tag `v4.4.0`. Step 4 should say: cite code at the app version Sage audited, not whatever is checked out. | Open | |
| 2026-10-27 | Ben, XAT | Setup lists only `pypdf`; validating `findings.yaml` needs `pyyaml` too. | Open | |
| 2026-10-27 | Ben, XAT | `guide_text.py find` prints its context lowercased and normalized, so every batch had to read `pages.jsonl` to copy verbatim text for `fix.replace`. A flag that prints the original text would remove that step. | Open | |
| 2026-10-27 | Ben, XAT | Schema gaps: `fix` holds one replace/with pair, but T1, T10, N6, W10 needed several edits on different pages, and W9 needed an insertion. Batches invented `extra_fixes`, `fix_p37`, `additional_edit`, a list-valued `fix`, and several note fields; the merge normalized them to a `fixes` list of `{printed_page, replace, with, also_on_pages}` or `{printed_page, add}` and one `notes` list. Also add `sage_suggestion` (Sage's suggested fix) and evidence kinds `guide`, `commit`, `requirement` (a design doc that records intent). | Open | |
| 2026-10-27 | Ben, XAT | Rules that did not fit: no class for UI layout (W11, button position, filed as `label`); no rule for a `missing` finding where the code shows the step is automatic (M6, reclassed `behavior`); no verdict for an unreproduced product observation with no guide issue (Q3, used `not-a-problem` and listed it under engineering observations); `ask-pm` options A/B ("guide matches app" vs "app matches guide") do not fit a guide-internal advice conflict (Q4); no rule for a finding where one quote is found and another is not (T5). | Open | |
| 2026-10-27 | Ben, XAT | Glob and Grep returned nothing or timed out on the Sage folder (spaces in the Downloads path) and under `%TEMP%`; a plain directory listing took 40-70 s. Listing each batch's file names in the batch prompt saves a step. In PowerShell, `git log -L` on a path with spaces needs the `-L` argument built in a variable first. | Open | |
