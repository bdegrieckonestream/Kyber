# Stage 7: Verify, QA, and parity

**0001:** Stage 8, Gate 3; Definition of done D1 to D11 (Section 1); parity oracle (Section 10.2); state ladder (Section 11); P8 Sections 8.1 to 8.9; 0002 Sections 5 to 13; P3 9.9 and 9.10 (check-off, Completion). **Readiness:** draft-able with known gaps as a degraded v0. The full definition of done is blocked: no hermetic e2e or MSW, no traceability generator, no Test Integrity Guard, no HTML Adapter, no engine harness, no recorded state-ladder fixtures.

## Purpose

Prove, with evidence a human can review without reading code, that the branch does what every `R-*` says, matches the legacy page wherever the class is Preserve, follows the mock where it should, and breaks nothing. Say plainly what could not be checked.

## Inputs

- The rollover branch (Stage 6 done), `brainstorming/requirements.yaml`, `qa/` working papers, the test plan, `run/decisions.md`.
- Legacy oracles: `evidence/legacy/` (requirements, `03-navigation.md`, screenshots already on disk). Mock oracle: `evidence/mock/renders/`.
- A local Synapse dev server; a local xperiflow at the rung the page needs, if running (0001 Section 11).

## Procedure

Every verifier writes P8 verdict records (`pass`, `fail`, `waived`, `not-run`, with evidence). `not-run` always states why.

1. **V1 Conventions:** the CI list on a clean checkout of the branch; a final `code-review` in a fresh subagent on the same diff as Stage 6 (packet and generated SDK excluded, [Stage 6](stage-6-build.md) step 7); the waiver ledger. Zero open findings at every severity, or each waived (DC-10b).
2. **Test integrity (basic):** compare test files and `it`/`test` titles on the branch against `origin/dev`: no deleted, skipped (`.skip`, `.only`, `.todo`), or weakened tests without a user-approved reason (P8 8.6).
3. **V3 Requirements:** build the traceability matrix by hand from test tags and results into `03-requirements.md`: each `R-*` has passing evidence at the levels its kind needs (P8 8.4 table) or a waiver; each Preserve has a parity check; each Drop an absence check; each Defer a ticket; each server-placed `enforces` cites the backend test. Move `R-*` status to `Verified` only with matching evidence (V8).
4. **V2 Design and UX:** token adherence by `rg` on the feature folder (arbitrary color or size values in `className`, color literals in `style`, raw HTML controls where onestack has one); the [Synapse UI standards](../synapse-ui-standards.md): every table uses TanStack Table with a `bg-black text-white` header, every filterable column has a filter button named `Filter {column}`, the selected row is `bg-accent` with `aria-selected` (no `primary-muted` or `cobalt` on rows), toolbar actions are tabler icon buttons with an `aria-label`, no control built from a mock control with no defined behavior, and each mock-versus-standard conflict is in `run/decisions.md`; structural comparison of each React state with its mock render (component inventory per region; differences are Transforms in the register or findings); keyboard reach of every control; axe if available.
5. **V4 Behavior:** the developer tests by layer; the fault cells the test plan marks high risk; live checks at the claimed rung only if local xperiflow is running, else `not-run`.
6. **Parity with legacy** (0001 10.2, cheapest first): input parity (each editor field in the LRs against its React control: field type, accepted values, and validation such as required, length, and character rules; a narrowing fails unless a quoted, non-delegated user decision covers it); data-level (same routes and the same request bodies, field by field with their accepted values, as the legacy backend operations; React shaping equals the C# shaping in the Lens trace); state parity against screenshots on disk and `03-navigation.md` variants (every legacy view state maps to a React state or a ledgered Drop); live OneStream (`localhost:9000`) **only for legacy states the screenshots on disk do not cover**, each one offered to the user as an opt-in (it is slow: run 01's screenshots covered every reachable state, so it was skipped), once the user has consented in this session, read-only: follow the nav entry's path, read each view, open a dialog and close it with Cancel, and put each legacy state beside the matching React state. Reaching a state that needs data to change (for example, creating a record to see its Update or Delete dialog) is a write and needs its own approval, plus approval to undo it. HTML Adapter parity is `not-run`.
7. **V5 QA** (0002): run the acceptance suites that exist; an action sweep of every control in every view on local Synapse, with "nothing broke" checks (no console error, no crash, page still usable); behavior mutants on the highest-risk `R-*` by hand if time allows; exploratory charters from `qa/charters/`, each finding replayed before it counts. Run the page as [../local-run.md](../local-run.md) says, on real data only ([below](#live-verification-uses-real-data)). The `data-cursor-ref` hydration warning is a harness artifact, not a finding.
8. **Evidence packs:** for each golden-path workflow, screenshots per step and a plain-language step log (video and trace when Playwright records them), indexed in `06-qa.md` and `qa/readiness.md`. Capture with CDP as [../browser-capture.md](../browser-capture.md) says (the zoom recipe at 1440, `scripts/cdp_png.py`); `browser_take_screenshot` crops to the panel. When a later UI change supersedes a screenshot, replace it with a new prefix (`v2-*`) and delete the old one at clean-up. Screenshots and videos stay local and git-ignored; never commit them ([README](README.md#no-media-in-git)).
9. **Triage:** product defect, back to Stage 6; spec gap, back to Stage 4 (affected `R-*` Suspect, G4 re-opened for them); test defect, back to the QA track. Each one is an incident. **Re-check after a fix** with the scoped tests ([Stage 6](stage-6-build.md#while-iterating-scoped-tests)): the feature, the touched shared modules, and the tests of features that import them. Run the full CI list at most once per round of fixes, and re-run V1 on a clean checkout once the last fix lands, before G7 and G8.
10. **Verification Report** in `verifications/0001-verification-rollover-{page}/` (P8 8.8): `index.md` with D1 to D11 verdicts and the **attention list** at the top (waivers, `not-run` items and why, test removals, Drops and Transforms the evidence touches, surviving mutants, mock differences not in the register, UX findings MEDIUM and above). For a small page, `02-design-ux.md`, `04-behavior.md`, and `05-test-integrity.md` may be folded into `index.md` as sections (run 01 used four files); `01-conventions.md`, `03-requirements.md`, and `06-qa.md` stay separate. Run `scripts/check_register.py <packet> --stage 7` and put its result in `index.md`.
11. **Batch review:** walk the user through every decision still `provisional` in `run/decisions.md`, riskiest first. An overturned decision marks its `R-*` Suspect and routes the work back (P3 9.7).
12. **Clean up the packet after G7** ([README](README.md#packet-hygiene)): delete what the list there names, remove the Stage 0 lint ignore, fix links to deleted files, and record in `index.md` what was removed and how to regenerate it. Commit locally.

## Live verification uses real data

User rule (2026-10-14): "We should not mock xperiflow data."

- Live verification and screenshots use the real local engine with real data, never a fake xperiflow backend or server.
- A state that needs data to exist (populated, locked, refused) is reached with real data on a local dev project. A write to set it up needs the user's explicit approval, per write, as for any write.
- A state that can't be reached with real data is recorded as **not verified live**, naming the automated test that covers it. It is never faked.
- A paused `R-*` (its ask open) is verified against its interim rendering from the register, and stays below Verified for its final behavior.
- When the shared Docker stack or OneStream on 9000 goes down from outside the run, live parity is `not-run` with the incident id; do not restart what another session owns ([../local-run.md](../local-run.md#which-engine-is-on-11177)).
- Stubbing the generated SDK module in Vitest tests ([../local-run.md](../local-run.md#tests-mock-the-generated-sdk-module)) is allowed. It is test isolation, not live verification.

Serving the design mock HTML locally for Stage 2's traversal is unrelated and stays.

## Outputs

`verifications/0001-verification-rollover-{page}/*`, `qa/readiness.md`, `qa/findings.yaml`, `qa/sessions/`, `R-*` status updates in the register, `run/decisions.md` reviewed.

## Gate G7 (0001 Gate 3, Completion sign-off)

Gate card: the attention list, D1 to D11 verdicts, the evidence packs, and the Loss Register unchanged since G4. Blocked while any `R-*` is below Verified without a waiver, anything is Suspect, any decision is provisional, the Loss Register changed after G4, or any Loss Register item was accepted only by delegation (the attention list does not carry it to approved). P3 asks for the developer and a QA member; record a missing QA member on the sign-off rather than inventing one.

## Tools

The CI list; `code-review` in a fresh subagent; the Cursor IDE browser on local Synapse (`http://localhost:<port>` from `npx next dev -p <port>`); `scripts/check_register.py`, `scripts/cdp_png.py`; `xpf-sim-run-with-caller` to reach a state-ladder rung, only if the user wants live checks; `sk-create-qa-ticket` for the human QA residue (0002 QD17).

**Time (run 01):** about 29 minutes: the live walk about 6 (most of it the capture workaround), states on a fake backend about 12 (since removed: real data only), the parity read, checks, report, and register about 11 (`run-log.md` in the Locations packet).

## Guardrails

- Live OneStream read-only only with consent in this session; every write (save, delete, create, import, run or queue a job) needs its own explicit approval.
- Real data only for live checks and screenshots; no fake xperiflow backend ([above](#live-verification-uses-real-data)).
- Healer rule (0002 Q4): fix locators and waits, never an assertion.
- Pixel comparison against legacy is never the test; information parity is.

## Gaps logged

- **Definition of done not reachable yet.** D4 (hermetic e2e), D5 (live e2e by rung), D6 (assured suites, mutants), and D11 (sweep in OneStream's engines) need the testing-strategy foundation and the engine harness; each is reported `not-run` with that reason.
- **No generated matrix or Test Integrity Guard** (P8 v0 items 1 to 4). The matrix and the integrity check are by hand.
- **No legacy renders.** The HTML Adapter is not started; state parity rests on screenshots on disk (including the shipped-UI screenshots Stage 1 may read) and live OneStream with in-session consent.
