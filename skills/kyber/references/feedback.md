# Kyber feedback

Read from the `kyber` skill's **Feedback** section for `/kyber feedback <note>`. `<kyber>` and `<root>` mean what they mean in `SKILL.md`.

**`/kyber feedback <note>`** records the user's note at any time, in or out of a run.

1. Pick the category yourself from the note: `requirement-miss`, `defect`, `slow`, `friction`, `bottleneck`, `clarity`, `principle-drift`. Pick the severity too.
2. Fill what the category needs from the note and the run: catch stage and earliest possible catch stage for `requirement-miss` and `defect`; for `principle-drift`, the principle's name from `<root>/PRINCIPLES.md`; cost, measured or suspected cause, fix target and expected savings for `slow` and `bottleneck`. Only when the note leaves a required field truly open, ask for it, all in one form with your recommended answer first.
3. Search the records folder's `feedback/` for an open entry with the same root cause. If there is one, run `kyber_run.py update <file> --note "<the new evidence>"` instead of writing a new entry.
4. Otherwise run `python3 <kyber>/scripts/kyber_run.py feedback --author <handle> --category <c> --severity <s> --title "<one line>" --happened "<what happened>" --wanted "<what the user wanted>"`, plus `--run <id>` inside a run (it fills the repo, playbook and item versions), and the category's fields: `--caught-at`, `--earliest-catch`, `--principle`, `--cost`, `--cause measured|suspected`, `--cause-text`, `--fix-target`, `--savings`, `--fix`. The author is the run block's handle; with no handle, use the local part of `git config user.email`, lowercased. Exit 2 lists what the entry is missing; fix and rerun.
5. Report the file written.
