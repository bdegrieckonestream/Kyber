# Live replay of a legacy page (only with consent in this session)

Use this to confirm a navigation path, read a label, or see a state the source cannot show. A read-only replay is optional. The [write replay](#write-replay-stage-1) is how Stage 1 settles what Save, Delete, and job runs do, whenever the user names a test project at G0. The first attempt (Locations, 2026-10-13) froze the shared browser after one whole-page accessibility search and never recovered, costing 8 to 10 minutes across 40 minutes of interleaved retries, so the rules below are strict.

**Off the critical path.** Replay only after `requirements.yaml` passes the final self-check, and never interleave it with authoring. Time-box it to **5 minutes** of wall time, or hand it to its own subagent (given this file, the planned clicks, and the LR ids to confirm) so it never blocks the main run. Skip it when runtime evidence already on disk covers the steps. When the time box ends, record what was confirmed and stop.

## Before the first click

1. **Consent.** The user has said, in this session, that you may use live OneStream read-only. Record it in `rollover-state.yaml` as a `consent` entry with `target: live_onestream` (or, for a P1 POC run, in `00-page.md`) with the user's words. Consent is never carried over from another session or document.
2. **Idle check.** List the browser tabs. If another agent's tab is on OneStream, or the tab shows a job or dialog you did not open, stop and ask. Never close or navigate another agent's tab; open your own.
3. **Plan the clicks.** Write the list of controls you will click, from the nav entry and the LRs to confirm, in `03-navigation.md` under "Live replay". Every one is navigation, a read, or a dialog you will close with Cancel. Nothing else gets clicked.
4. **Passive recorder.** Start recording network requests (server-task and display calls only) before the first click, and save the list to `lens-runs/run-NN/live-net-*.txt`. Do not send requests yourself.

## While replaying

- **Never** run a whole-page accessibility snapshot or a text search on a OneStream page (`browser_snapshot`, `browser_find`, or the equivalent): the DOM is very large and serializing it froze the browser. Use targeted locators by role and name, or a small evaluated script with a short timeout (a few seconds) that returns only what you need.
- **Never click** Save, Delete, Create, Add (confirming), Import, Run, Queue, Restart, Archive, Export, Apply, or any designer or edit-mode control outside an approved write plan. A dialog that writes when it opens (run 02: Update wrote `XFW_FOR_LibraryAttributes` on open) counts as a write.
- **Screenshots:** the Playwright MCP may write only under the user profile. Save to `~/.playwright-mcp/<run-slug>/` and copy each file into the package's `screenshots/` folder with a name that says the step and state.
- **Stop rule:** after four failed actions in a row, or any sign the browser is stuck (a call that times out twice), stop. Record the page, the target, what you saw, and the blocker in `03-navigation.md`; do not retry in a loop. Tell the user if the browser needs a restart.

## What you may record

| Seen live | Becomes |
| --- | --- |
| A planned step clicked and landing as expected | Step status `replayed`, with the run id and the screenshot |
| A label, message, or state on screen | Evidence `found_by: screenshot` (the image) or `runtime` (your written notes), with the run id; may promote an LR to `observed` |
| Something that contradicts source | A `corrects` entry or a new unknown; never overwrite the source fact |
| A state you could not reach without a write | The unknown stays `open` with `declined: <the write it needs>` |

Close every dialog you opened with Cancel, return the tab to where it started, and stop the recorder.

## Write replay (Stage 1)

User decision (Features > Library run 02, 2026-10-14): "Its ok to make writes, we should do that in the first stage so we can know the requirements well". Run 02 ran Stage 1 read-only, so Save, Delete, and the job paths (U-4, U-5, U-8, U-19) stayed unknown, and three write runs settled them only after Stage 4 had drafted `R-*` on top of them.

1. **One consent per named test project.** G0 asks for the environment, application, project, and build to write on, with the other G0 questions. Record one `writes_approved` entry per project: the actions, `not_approved` (other projects or builds, pipeline state, anything not listed), the quote, and later the cleanup. Another project needs its own consent.
2. **Write plan.** Before the first write, write in `03-navigation.md` the exact sequence for each unknown it settles, what each step leaves on the server, and the cleanup that removes it, so the user approves it in one answer. Cover every action path end to end: each Save (valid and refused), each Delete (cancel and confirmed), and each job run through to completion and the page state after it. Check each target first: a generator with no PBM workflow turned run 02's "Save incomplete" step into a create (IN-2).
3. **Jobs run only while the xperiflow job caller runs** (user, D-62). Before a step that queues a job, check it in the user's Docker CLI (`ben-datasense-workflows`, `xpd`): `xpd caller status`; if it is down, `xpd caller start`. A user without `xpd` starts the caller the way their Lumen setup does, or the job path is recorded as not verified live ([SETUP.md](../SETUP.md#lumen)). `xpd up` starts the caller unless `-NoCaller` is passed. **Never pass `-Yes` to `xpd caller stop` or `restart`**: it cancels in-flight jobs. A caller start sys-cancels jobs left `running` on its own server; a job still `queued` is picked up (run 02 job 2003, IN-3).
4. **Shared Docker stack.** Other sessions use the same stack. Read `xpd status` only; start the stack only when it is down and idle, and never restart, remove, or stop it while another session's job runs. Before an unattended run, agree one owner of the stack (IN-4: another session's recovery restarted WSL, which stopped OneStream on 9000, and cancelled job 2003).
5. **Run it in its own subagent**, given this file, the plan, and the unknowns, writing only `evidence/legacy/`. It stops at the first step that leaves the plan and records it as an incident; it never improvises a cleanup write.
6. **Clean up and prove it.** Delete what the run created, then check the project is back to its starting state (the page, plus a read-only `onestream_db` count where a table holds it; run 02: `FOR_8` `dbo.Generator` 0 rows). Records no page can remove (workflow instances) are listed in the cleanup note. Log each write and the cleanup in `rollover-state.yaml`.
7. **Finish before G1.** The G1 card lists what the replay settled and what stays open, so Stage 4 starts from complete legacy requirements. A path the plan could not finish (no caller, a disturbed stack) stays an open unknown with the reason.
