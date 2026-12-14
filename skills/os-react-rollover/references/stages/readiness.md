# Readiness: the whole workflow, for Locations first

Snapshot 2026-10-13, updated after the user's decisions that day. Written from the design docs, the P1 Case 2 brief and runtime scan (legacy facts only), and read-only checks of the repos; no stage was run for this file. Update it after each run. Stage 1 run 01 has since finished on Locations and on Feature Library; what it changed is in [Stage 1 runs 01](#stage-1-runs-01-what-was-deferred). Locations run 01 then ran Stages 0 to 7 with delegated gates; the user's UI feedback on it (2026-10-14) is in [Locations run 01: UI feedback](#locations-run-01-ui-feedback-2026-10-14), the address-field postmortem in [its section](#locations-run-01-address-field-postmortem-2026-10-14), and the fold of the rest of its feedback in [its own section](#locations-run-01-feedback-folded-2026-10-14). Features > Library run 02 (Stages 0 to 8) is in [its section](#features--library-run-02-feedback-folded-2026-10-15), and AI Services Log run 03 (the first Dash page) in [the last section](#ai-services-log-run-03-feedback-folded-2026-10-16).

## First end-to-end page: Locations (P1 POC Case 2)

**Legacy:** `FOR:1.2.2`, Model Build > Configure > Locations (FSLT section 1, inner option 2, page 2; `LocationsPageDefinition`; root `0_Frame_FORCL`), with two sub-pages: View Selected (`FOR:1.2.2.1`, default) and View All (`FOR:1.2.2.2`). The page lists, creates, updates, and deletes project Locations (name, description, address that Xperiflow geocodes), shows the selected Location as two cards over a BI Viewer world map, and in View All shows a total, a grid of all Locations, and a map of all points.

**Synapse target, from the project layout (not decided by the rollover):** `MODEL_BUILD_NAV` > `configure` > `{ id: 'location', label: 'Location' }` (`src/features/forecast-project-layout/project-nav.ts` line 52). Its route file `src/app/(ui)/[application]/forecast/projects/[projectId]/model-build/[buildinfoId]/configure/location/page.tsx` renders `<PagePlaceholder title="Location" />`. The Model Build `layout.tsx` already draws the project shell (section sidebar, top bar, build statistics footer). There is no route for View Selected or View All and none will be added: they become in-page views. The legacy name is "Locations"; the nav label is "Location" (the label belongs to the project layout, so it is not changed by this rollover).

**Mock (updated 2026-10-14):** `C:\Users\bdegrieck\Downloads\SensibleAI Forecast Onestack Theme vCFH`. Target export `SensibleAI Forecast v3 OneStack.dc.html` (onestack; sha256 `CDC4BD250F48F3C2955D7AD3A5C3B6787CB8F385E990529D51C674DAD08B6CE0`), whose Locations screen is `isCfgLocation` (line 2904) with `location-map.html` embedded (line 2954). It supersedes the Aether `SensibleAI Forecast v2.dc.html` that run 01 used; for Locations the swap is a source change (P3 9.11). The `uploads/shipped-ui-screenshots/` folder is legacy evidence (the same 16 files as the older folder), and none of them shows Locations.

### Per stage

| Stage | Readiness | Locations specifics |
| --- | --- | --- |
| 0 Intake | Draft-able with known gaps: no Atlas | Identity, sub-pages, and the Synapse route are known (above). Needs: confirm the unit (whole page, both views), Jira key, worktree and branch. Live OneStream read-only consent is granted for this session |
| 1 Legacy dossier | Draft-able with known gaps: unproven; Lens v0 only on `feature/sai-lens-v0` | Run 01 done, unscored (`p01-poc-case-2-locations/skill-run-01/`): 46 LRs, 14 unknowns, 1 shared surface (the swapped-in null-data filler); BI Viewer decoded by hand (now `scripts/decode_biviewer.py`); the live replay froze the browser and was stopped. Hard parts the Lens may miss (Case 2 brief Section 5): BI Viewer layouts are Base64 inside XML and bind by table name; a user-dependent accessibility switch picks grids instead of the BI Viewer; selection lives in a parameter, session state, and the BI Viewer cache; Add, Update, and Delete dispatch through `{Option=\|!optionChoice_FOR!\|}`; dead artifacts (the "Show X" toggle and its C#, `{option=location}` with no case). Runtime evidence on disk: brief screenshot 01 and runtime-scan screenshots 02 to 12 (both views, empty state, the Add dialog, the pipeline-complete guard message, the grid header menu, map hover). Not reached: the Update and Delete dialogs, validation and success messages, gated and navigation-blocked states, the accessibility variant, selection across two or more Locations |
| 2 Mock requirements | Draft-able with known gaps: no Mock Reader; new `MR-*` format | Run 01 used the Aether v2 export. Next run: the onestack v3 export (above), which names onestack components directly. A control with no defined behavior is removed at G2 (the View Selected / View All toggle). Stage 2 must not open `uploads/` |
| 3 Backend readiness | Draft-able with known gaps: no Contract, Route Guard, or Consumer index | Synapse's spec already has all five legacy calls (`tsf-get_locations`, `tsf-post_location`, `tsf-get_location`, `tsf-put_location`, `tsf-delete_location`) and `tsf-get_locations_assignment_count`, so RC1 likely passes. **Likely rule gap:** the "pipeline job is complete" lock on Add, Update, and Delete is enforced by OneStream C# (`CheckNavigationRestrictionDialog("PostPipelineModelBuildActions")`); `rg` found no build-state guard in xperiflow's `locations_resource.py` or `location_resource.py`, so confirm in the service layer, then grade RC3. Known server rule: an updated name containing "- created" is rejected (server tests). Unverified: geocoding on POST and PUT, and where the 150/255/255 length limits are enforced. OneStream-owned items: the accessibility group check (FSL `AccessibilityHelpers`, `BRApi.Security`) and a cross-page write of the Events parameter `CE_TimeInterval_FORCE`; no `XFW_*` tables, no Websmith content on the page |
| 4 Reconciliation | Draft-able with known gaps: ran once (run 01, delegated); `scripts/check_register.py` validates and renders; no matcher | Expected asks: the accessibility grid variant (drop or replace); the map; the View All click-to-select that does nothing in legacy (observed dead); the default selection (API row 0 against the grid's name sort); engine-created "- created" Locations; whether the pipeline lock is an integrity rule. The shipped-UI screenshots do not cover this page, so they add nothing here |
| 5 Design and plan | Draft-able with known gaps: no map primitive, no TanStack Table on `dev`, golden pages unmerged | Route is given (above); View Selected and View All become an in-page view (URL query if shareable). **No map component is decided**: DC-5 covers tables and charts only, onestack has none, and the legacy map is a DevExpress GeoPointMap over a shaded shape map with no tiles (the "powered by Google" mark is a static image). The left grid (3 columns, single select, sort, column menu) is a TanStack Table with the [standard styling](../synapse-ui-standards.md#tables-interim-until-onestack-ships-table-styling); its Filters and column menu become header filter popovers, not a loss. Legacy dialogs are full-height right-docked windows; target is `Dialog` or `Sheet`, mock wins (P1-MAP-OQ-3) |
| 6 Build | Draft-able with known gaps: no `verify` script, arbiter, Playwright, or MSW | Replace `PagePlaceholder` in the existing `page.tsx`; the project shell's chrome is a boundary, not rebuilt. No backend lane unless G4 makes the pipeline lock an integrity rule (then an additive xperiflow guard and reason code, and G8 approvals) |
| 7 Verify and QA | Draft-able as a degraded v0; full D1 to D11 blocked | Legacy oracles: screenshots 01 to 12 plus live OneStream read-only (consented this session). Two known local projects: pipeline-complete `PennyBlackPreCovid_20260924_024359` (id 92733, one Location, Add, Update, Delete refused) and Configure-phase `PennyBlackPreCovid_20261006_212653` (id 18579, zero Locations, Add opens). Reaching the Update and Delete dialogs, validation, and success messages needs a created Location: a write that needs its own approval (and approval to delete it after). Accessibility variant needs a user in that group. No hermetic e2e, engine harness, or HTML Adapter |
| 8 PR and disposition | Draft-able with known gaps: approvals per action; OQ-17 | Disposition covers 12 files in the Location folder, the `Ws*Service` branches, dead C# (`OnCLShowXLocationsButtonClick`, `CLShowAllLocations`, `CLShowSingleLocation`, `GetCLMapOptionButtonTextContent`), and the framework `AccessibilityHelpers` (Shared, decide later). Needs a Jira key and two human reviewers |
| 9 Flywheel | Draft-able with known gaps: OQ-24 | Lens gaps from Case 2 (BI Viewer decode, table-name binding, accessibility switch) go to the P1 ledger |

No stage is fully ready, and none is blocked outright; Stage 7's full definition of done is the one that cannot be reached today.

### Decided (2026-10-13)

- **First page:** Locations.
- **Routes:** taken from `project-nav.ts` and the existing `page.tsx`; never decided by the rollover.
- **Mock source:** the vCFH folder's Aether v2 export (plus `location-map.html` if it covers the page), for layout and behavior intent; components map to onestack in Stage 5. **Superseded 2026-10-14** by the onestack v3 export (above).
- **Shipped-UI screenshots:** legacy evidence; Stage 1 may read them by explicit path only; Stage 2 never opens them.
- **Live OneStream:** read-only allowed once the user consents in the session (granted this session); every write needs its own approval.

### User decisions still needed, with recommended defaults

| # | Decision | Recommended default | Why |
| --- | --- | --- | --- |
| 1 | Unit of the run | **The whole Locations page, both views** | The page is small (five backend calls) and both views share the left pane and selection |
| 2 | Run mode and stops | **Check-ins**, stop after every stage and every build milestone | DRAFT skill; 0001 pilot runs check-ins |
| 3 | Workspace and ticket | Worktree `C:\dev\repos\ai-xperiflow\synapse-rollover-locations` on `bdegrieck/<XF-key>-rollover-locations` off `origin/dev`; packet `docs/worklog/<date>-rollover-locations/`; a Jira key for the PR | A sibling of `xperiflow` keeps `npm run sync:spec` working; the user's checkout stays on its branch |
| 4 | Packet layout (source documents in `evidence/`, consolidated register in `brainstorming/`) | **Accept** | Keeps the blind sides apart and leaves Stage 1 unchanged ([README](README.md#packet-layout)) |
| 5 | `MR-*` format | **Mirror `legacy-requirements/v0`** minus legacy-only fields | The matcher compares like with like |
| 6 | Map component (new for Locations) | Decide at G5. Recommended: **a client-side point map with no tile service or API key** (the legacy map uses no tiles), added with a dependency ownership note; follow the mock's layout | DC-5 covers tables and charts only; onestack has no map; a keyed tile service brings licensing and egress questions |
| 7 | Table primitive | **Add `@tanstack/react-table`** with an ownership note. Now the standard (2026-10-14); it supersedes run 01's plain table (D-27, D-36) | DC-5; [UI standards](../synapse-ui-standards.md) |
| 8 | Accessibility grid variant | Ask at G4. Recommended: **one accessible design for everyone** (the Locations table is always present; the map has a text alternative), recorded as Transform; drop the group switch | It depends on OneStream security (tier 4) for a choice the React page can make unnecessary |
| 9 | View All click-to-select (dead in legacy) | **Do not build it unless the mock asks for it**; record the legacy behavior as a quirk | Observed dead (runtime scan Section 8 row 17, AC-RT-L-04) |
| 10 | Pipeline-complete lock | **Treat as integrity** (the stricter rule) and ask at G4; if confirmed, an additive xperiflow guard with a reason code | No server guard was found on the location routes; a browser can skip a client-only rule |
| 11 | Cross-page write of `CE_TimeInterval_FORCE` | **Drop** (a C#-internal value, P5 role), with a note for the Events rollover | Not visible on this page |
| 12 | Live writes for evidence | **None by default**; ask per write (for example, create one test Location in project 18579 to reach the Update and Delete dialogs, then delete it) | Writes always need their own approval |
| 13 | Council calibration at Stage 4 | **One ROLL skeptic subagent pass** | The rollover council roster is not adapted |
| 14 | Backend changes beyond decision 10 | **None** unless a need is Missing; waive RC4 and RC5 per low-risk need at G4; never waive RC3 for an integrity rule | P6 |
| 15 | Sign-off recording | **In-session quoted approvals** until the PR exists | No PR before G8 |
| 16 | Completion sign-off roles | **Developer alone, QA member recorded as missing** | P3 asks for a QA member; none is named |

### Top blockers for an end-to-end Locations run

1. **No map component.** The page's main visual has no decided primitive in Synapse or onestack (decision 6), and the mock's map design is not yet read.
2. **Mock coverage.** Resolved for the mock source: the onestack v3 export covers Locations, so elements are read, not mapped by hand. Run 01 found the mock draws no loading, error, read-only, or empty-message state (`evidence/mock/skill-feedback.md` item 7).
3. **Stage 1 is unproven on a BI Viewer page.** Run 01 decoded the BI Viewer content and the accessibility switch by hand, but nobody has scored it; misses there flow into every later stage.
4. **Legacy evidence that needs writes.** The Update and Delete dialogs, validation, and success messages can only be seen after creating a Location, which needs explicit approval; the accessibility variant needs a user in that group.
5. **The pipeline lock may live only in OneStream.** If G4 calls it an integrity rule, an xperiflow lane is needed, with its own approvals (G8).
6. **No hermetic test foundation in Synapse** (no Playwright test dependency, no MSW, no `npm run verify`): D4, D6, and D11 are `not-run`.
7. **Every middle-stage tool is by hand,** and TanStack Table and the golden pages are not on Synapse `dev`.

## Secondary: Feature Library (P1 POC Case 3)

Rolled over in run 02 (2026-10-14 to 15, [below](#features--library-run-02-feedback-folded-2026-10-15)). The notes here are the pre-run snapshot.

- **Identity:** `FOR:1.2.3.1`, the Library sub-page of Model Build > Configure > Features (`FeaturesLibrarySubPageDefinition`, root `0_Frame_FORCFLF`). **Route from the project layout:** `MODEL_BUILD_NAV` > `configure` > `features` (`project-nav.ts` line 53), `.../configure/features/page.tsx`, a `PagePlaceholder`; Library, Events, and Source become in-page views.
- **Stage 1:** run 01 done, unscored (`p01-poc-case-3-feature-library/skill-run-01/`): 75 LRs, 18 unknowns (2 resolved), 8 surface references of which 6 are frame chrome that now belong to the Model Build frame package. The Add dialog's body is a Websmith component workflow (no deriver); the Package dialog belongs to the Events page (shared surface).
- **Stage 2:** the onestack v3 export; whether it covers Features > Library is unknown. Shipped-UI screenshots may include Features views; Stage 1 may use them.
- **Stage 3:** Synapse's spec has every route the legacy page calls (generator collection and PBM, generator configurations GET, POST, PUT, bulk-delete, compatibility, package apply, Conduit jobs, component-workflow instances). From P6 Section 10: generator writes are enforced but have no reason code; `XFW_FOR_LibraryAttributes` is an edit buffer (relocate to React draft); "offline build is read-only" is open (P6-OQ-3).
- **Decisions to carry:** the unit (Library only, or all three views); the Add-generator workflow (recommended: development-only Dash iframe from `dashBaseUrl`, recorded as Defer with a ticket for a native port, OQ-6); the Package dialog as a boundary; TanStack Table for two grids.
- **Extra blockers beyond Locations':** no deriver for embedded Websmith content; three screenshots cover part of 18 reachable views.

## Stage 1 runs 01: what was deferred

Both runs' `skill-feedback.md` (Feature Library 23 items, Locations 19 plus 3 notes) were folded into the skill on 2026-10-13. These were deferred, not adopted:

- **The Model Build frame package** (`FOR:1`) is a new unit of work: one Stage 1 run with the frame as target, before or alongside the next Model Build page. Until then pages write `frame: { path: not built }`. Its counterpart in Synapse is the existing project shell.
- **Lens fixes** behind the workarounds (names-only `find`, Q1 labels, `latest.txt`, message boxes and `StopUIAction`, session state, BI Viewer decode, parent-page aggregation, guard reachability, XBR pin, `not_indexed` in coverage): tooling ledger rows 61 to 73. The skill keeps the workarounds until each lands.
- **A C# port of the validator** under `eng/`: wait until the format settles; the Python script is enough for draft runs.
- **A "types referenced" Lens query** to make the `fsl` and `fdf` layer checks structural without a source read: part of ledger row 52 item 4.
- **Recording the format extensions in the P3 doc**: the v0 format says changes go there; not done yet.
- **Bringing the two run-01 packages up to the new rules.** `scripts/render_and_check.py` reports 0 problems on Feature Library (11 warnings: no `given_vocabulary`, single-message guards) and 6 on Locations (the null-data filler needs `entry: swapped_in`; five open unknowns are not cited back by the LRs they affect). Feature Library also still carries its 6 frame surfaces as page surfaces, and Locations a `chrome_surfaces` list, where the rule is now one frame reference. The run folders were left as produced.
- **Restart the Playwright MCP** before the next live step: the Locations run left it frozen with two tabs open.

## Locations run 01: UI feedback (2026-10-14)

Run 01 (packet `synapse-rollover-locations/docs/worklog/2026-10-13-rollover-locations/`) ran Stages 0 to 7 with every gate delegated ("proceed without my approval for now"). The user's review of the built page is now [../synapse-ui-standards.md](../synapse-ui-standards.md), referenced from Stages 2, 4, 5, 6, and 7:

- **Tables (interim until onestack ships table styling):** TanStack Table, black header with white text, a `ColumnFilterPopover` filter icon in every filterable column header, the selected row in `bg-accent` (`--os-gray-100`), not the mock's light blue. Supersedes run 01's plain table (D-27, D-36) and its drop of the legacy grid Filters and column menu (A-3).
- **Dead mock controls are removed.** The View Selected / View All toggle did nothing in the mock; Stage 2 recommended a behavior for it (CL-LOC-1), the run built it (D-16), and the user removed it. The skill's G2 would have asked; the recommended default is now "remove", and delegated runs take it.
- **Mock source:** the onestack v3 export supersedes the Aether v2 export for Forecast pages. Where the mock conflicts with a standard, the standard wins, recorded as a decision. Toolbar actions are tabler icon buttons (`IconPlus`, `IconTrash`, `IconPencil`).

## Locations run 01: address-field postmortem (2026-10-14)

Run 01 turned the free-text Address input into a country dropdown. Legacy has a free-text, multi-line Address box that feeds `InputAddress`. The mock's Address is a free-text input too. The backend sends the text to Google geocoding and stores the formatted address it returns. Postmortem: `docs/worklog/2026-10-08-dashboard-rollover-agent/brainstorming/0001-problem-solutions/p01-onestream-lens/p01-poc-case-2-locations/address-field-postmortem.md` in the synapse repo.

**What went wrong.** Stage 2 read the field's meaning from the mock's country-only map click and its one seed row ("United States"), and recommended "a country" (CL-LOC-4). G2, delegated, took it (D-18). Stage 3 proved the server geocodes free text, but reported only the side effect ("one Location per country"). Stage 4 labelled the pair `reworked`, which is only logged, and applied the side effect's ask (A-2) as a delegated default; A-9 then dropped the legacy Address character check. Stages 5 to 7 tested the register as written, and parity never compared input types. **Root cause:** no rule said an input's accepted values are a requirement, and the run read "proceed without my approval for now" as answering asks, though DC-11d says asks always go to the user. `c6d1b48` had also made delegated runs take every G2 recommendation.

**Folded in:**

- **Stage 2:** each input's accepted values come from the element itself (type, constraints); other writers, such as a map click, are recorded separately. A recommendation never narrows an input, and sample values are not evidence. Delegated runs take G2 defaults only for presentation and dead-control entries; entries about what a value means or what an input accepts stay `provisional` for Stage 4.
- **Stage 3:** each request field's accepted values and the server's handling of them (for example, geocoding). A G2 answer that narrows a field the backend accepts re-opens that clarification.
- **Stage 4:** a difference in accepted values is a `contradiction`, which is asked. Accepted values follow legacy unless the user decides otherwise. Recommend the legacy behavior when the backend supports it. A delegation never answers an ask that drops, defers, or narrows a requirement; the ask is flagged and only the affected requirements wait. The skeptic pass is required in delegated runs.
- **`SKILL.md` and the stages README:** delegation covers gates, not asks (DC-11d).
- **Stage 5:** the screen contract lists each field's accepted values; an `R-*` that rests on a delegated decision is at least `med` QA risk (since the fold below, set by the QA subagent in Stage 6).
- **Stage 7:** input parity against the LRs (field type, accepted values, validation); data-level parity compares request bodies, not only routes; G7 is blocked on a loss accepted only by delegation.
- **UI standards:** the precedence rule covers how a control looks, never what it accepts.

**Not folded in:** naming a "delegated test run" mode in the run modes (postmortem, `SKILL.md` and README section). The page fix itself belongs to the agent that owns the Locations worktree.

## Locations run 01: feedback folded (2026-10-14)

The rest of run 01's feedback is folded in: the packet's `skill-feedback.md` (Stages 3 to 7), `evidence/mock/skill-feedback.md` (Stage 2), and `evidence/legacy/skill-feedback.md` (the Stage 0 and packet fix-up section), plus lessons from the session that followed. Each item there is annotated with its disposition and where it landed. In priority order:

1. **Local run recipe** ([../local-run.md](../local-run.md)): the worktree's `.env` and `.env.local`, `npx next dev -p <port>`, the local-only mapping edit, the `.next\dev` reset, which engine is on 11177, and the DB pool restart.
2. ~~**Mock backend** as a named technique~~: withdrawn the same day; see [user feedback below](#user-feedback-real-data-only-2026-10-14).
3. **Stage 3:** resource scope from the route's path parameters; a mismatch is an ask.
4. **Stage 3:** client-only needs with a licence check.
5. **Stage 4:** `scripts/check_register.py` validates and renders the register; Stage 2's `mr_check.py` is now `scripts/check_mock_requirements.py`.
6. **Screenshots** ([../browser-capture.md](../browser-capture.md)): CDP capture with a clip, `scripts/cdp_png.py`, the tiled and cropped captures, the false hydration warning.
7. **Packet hygiene** ([README](README.md#packet-hygiene)): Stage 0's lint ignore for the Lens runs; the clean-up after G7.
8. **Smaller rules:** Stage 3 reads the route handler first, treats readiness entries as unverified, and names the integrity-versus-decision escape; Stage 4 spells out plurals and placeholders and writes only Draft or Baselined; Stage 5 has a no-golden-page fallback and the screen contract's public entry for tests; Stage 6 mocks the generated SDK module and budgets for lint-staged; Stage 7 may fold verification files, makes live parity opt-in per uncovered state, and has run 01's time; runtime budgets in the README.
9. **QA design** moved from Stage 5 into one blind design-and-authoring subagent in Stage 6.
10. **Stage 0 and Stage 2:** the worktree path, `--no-track`, a branch without a key, the packet before G0, `page_id` and `key_prefix` in the scope card, `consent` as a list, `produced_in`, the Stage 1 store pin, reusing an older Stage 1 package, the `rg` guardrail; Stage 2's own format and neutral example, draft MRs before G2, the `clarifications` field, the missing-screen checklist, and the traversal recipe.
11. **Validator:** `render_and_check.py` checks unknowns both ways, widens the symbol hint to ten lines, and fails on `chrome_surfaces` in final mode. On the Locations package the reverse check finds three one-way links (LR-LOC-9 cites U-1; LR-LOC-15 and LR-LOC-16 cite U-7), left as produced; the hint warnings drop from 6 to 1.

**Rejected:** a decision status `ask (delegated default)` and `asks_delegated` (Stage 4 feedback). Superseded by `22299b9`: a delegated run flags an ask in `asks_open` and pauses only what it affects; it never applies an ask as a default.

**Deferred:** nothing new. Still open from earlier: a C# port of the validators, the Lens fixes behind the workarounds, and the Model Build frame package.

## User feedback: real data only (2026-10-14)

The user, on `scripts/mock_xperiflow.py`: "We should not mock xperiflow data." The fake xperiflow backend is removed: the script, `local-run.md`'s "Mock backend" section, and its mentions in Stages 6 and 7, `browser-capture.md`, `lens-and-scripts.md`, and the stages README.

**Folded in:** Stage 7's [real-data rule](stage-7-verify-and-qa.md#live-verification-uses-real-data), cross-referenced from `local-run.md` and Stage 6. Live checks and screenshots use the real local engine with real data; a state that needs a write to set up asks the user per write; a state real data can't reach is **not verified live**, naming its automated test. Stubbing the generated SDK module in Vitest stays (test isolation, not live verification), and so does serving the design mock HTML in Stage 2.

**Locations run 01:** the seven fake-backend screenshots (`mock-03` to `mock-09`) are deleted from the packet; the reachable states are re-captured on Docker project 8 build 1 (`v4-*`), and the rest are recorded as not verified live.

## Features > Library run 02: feedback folded (2026-10-15)

Run 02 (packet `synapse-rollover-feature-library/docs/worklog/2026-10-14-rollover-feature-library/`, XF-19433) ran Stages 0 to 8: check-ins through G2, then G4 to G7 delegated for an overnight run with 15 asks open (D-60), so 44 of 55 `R-*` stayed paused; G8 published draft PR [DataSenseSoftware/synapse#160](https://github.com/DataSenseSoftware/synapse/pull/160). Its `feedback.md` and `evidence/legacy/skill-feedback.md`, and the lessons in `run/incidents.yaml` (IN-1 to IN-4), are folded in; each item there says where. From the user:

1. **Where to answer** ends every gate card and every request for input: links, open ids, blocking or can wait ([README](README.md#gate-card), `SKILL.md` "Start or resume").
2. **Live writes in Stage 1**, one consent per named test project, replaying Save, Delete, and job runs end to end with cleanup, before G1; the job caller check (`xpd caller status|start`, never `-Yes`) ([../live-replay.md](../live-replay.md#write-replay-stage-1), Stage 0 step 6, Stage 1, `SKILL.md`).
3. **The Dash job tracker is a known shared surface**: a page rolls over only when it shows it and the iframe URL ([../navigation-and-surfaces.md](../navigation-and-surfaces.md#known-shared-surfaces), `SKILL.md` step 5, Stages 4 and 5).

From the run: what a bare "proceed" covers (README); parse `rollover-state.yaml` after every write (README); file ownership for parallel stages (README, Stage 2); re-running Stage 1 over a prior run (Stage 1); asks in one batch before an unattended run and the `interim` rendering of paused `R-*` (README, Stages 4, 5, 7); no Prettier on the packet and a Stage 0 `.prettierignore` (README, Stage 0); the zoom capture recipe as default and `--directory` for the mock server ([../browser-capture.md](../browser-capture.md)); `.npmrc` and `node_modules` in a new worktree, the shared Docker stack ([../local-run.md](../local-run.md), Stages 5 to 7); the repo's PR template over a PR skill's copy, and the milestone check (Stage 8).

**Not folded in (proposed script changes, run 02):** `prepare_page.py` writes a `requirements.draft.yaml` (or `stubs.yaml`) that `draft_requirements.py --compare` reads by default; prepare emits a heading index per large dossier range; a script that maps a prior run's `<file>:<lines>` citations to the new run by text; `render_and_check.py` accepts `frame.dialogs` entries as boundary owners and checks them; `check_register.py` accepts a verbatim legacy label with `(s)` (SK-12) instead of failing every plural shortcut, and checks `interim` on paused `R-*`. **Not reproduced:** "`lens-runs/run-NN/json/` was not git-ignored": prepare has written `json/.gitignore` since `9302c59`. **Owned elsewhere:** `sk-create-xperiflow-pr` Template C is out of date against Synapse's template (proposed to that skill's owner).

## AI Services Log run 03: feedback folded (2026-10-16)

Run 03 (packet `synapse-rollover-ai-services-log/docs/worklog/2026-10-15-rollover-ai-services-log/`, XF-19435) rolled over an xperiflow Dash page (`XPF-DASH:/ai-services-log`), the first whose legacy side is not a OneStream dashboard. Its `feedback.md`, `evidence/legacy/skill-feedback.md`, and the lessons in `run/incidents.yaml` (IN-1, IN-2) are folded in:

1. **Chat links** (user): absolute path with no `#anchor`, lines as text; the worktree must be a Cursor workspace folder before the G0 card ([README](README.md#gate-card), Stage 0 step 7, `SKILL.md` "Start or resume").
2. **Websmith (Dash) pages:** `legacy_kind` in `rollover-state.yaml`; a G0-approved route outside `project-nav.ts`; the Stage 1 hand procedure (static read, `/_dash-dependencies`, callback-to-repository walk, live sweep before LRs); open adapter names, runtime notes in `capture/live-sweep.md`, `surface: dashboard` with a note; the nav-map Dash shape; Stage 3 maps service calls to REST routes with `xbr: none` (`SKILL.md`, README, Stages 0, 1, 3, 5, [format](../requirements-v0-format.md), [navigation](../navigation-and-surfaces.md#dash-pages-websmith-dash)).
3. **Stage 3 check-in card** listing Missing and Partial needs with their G4 options.
4. **Formatting literals** checked by hand against the cited line (`SKILL.md` step 9, Stage 1 G1); **Stage 4 always asks** for a new public URL parameter and new user-facing text.
5. **Stage 5:** reuse search before any new component, a "reuse checked" column, the G5 card's nearest-existing list; a timeline or Gantt row; the `asOf` pattern for times relative to now; the 401 handoff as a G5 decision; locators re-derived when a G5 answer swaps a control; the impl-doc composables reference corrected.
6. **Stage 6:** build variables on the build line only; scoped `npx vitest run` while iterating, the full CI list at most once per review round and once before G8 (also Stage 7 re-checks); stage each milestone by path, no staged `git mv`; a placeholder entry at M2 for a new route so the QA author shows a red run; contract updates in the decision's commit.
7. **xperiflow 7-layer rule** (user, after M1 put an engine, raw SQL, a pandas helper, and capacity arithmetic in the activity-summary resource; fixed in xperiflow `370cdbb365`): read `py-design-package-architecture` and `xpf-new-fastapi-endpoint` before any xperiflow code; logic in a service, data through a repository and unit of work, wiring in an entrypoint and `Depends`; extend the owning service first; a neighbouring resource is not precedent; Stage 3 and the Stage 5 sub-design name the service, repository, and entrypoint; Stage 6 reviews the xperiflow diff against the rule ([Stage 6](stage-6-build.md#xperiflow-7-layer-rule), Stages 3 and 5, `SKILL.md` guardrails).
8. **Local run:** a separate branch engine mounts `docker_xperiflow-cache`, `/mnt/c` or a derived image for branch code, a temporary env file, Docker API drops on Rancher, the 60-second mapping cache, and read-only GETs on 11177 as a fallback ([../local-run.md](../local-run.md)).

**Second pass (2026-10-16), lessons from the packet's `run/incidents.yaml`, `run/decisions.md`, `run/checkpoints.md`, and `verifications/.../01-conventions.md`:**

9. **Branch engine** (IN-2, D-61, G8-xpf): read the engine config on both engines before comparing config-derived numbers; confirm baked files with a `docker cp` read-back; rebuild after every xperiflow commit the live checks cover and record the commit each check ran on; Docker retries time-boxed to three attempts, leftovers listed in the incident; replay a branch-engine 5xx on 11177 before calling it a defect ([../local-run.md](../local-run.md#a-separate-engine-for-the-branch)). Stage 8's PR bodies and G8 card say when the PR head is newer than the live-checked commit.
10. **URL hooks** (D-60, R3-M1): Stage 5 searches `src/hooks/` and other features' URL hooks and uses the shared pending-write handling; Stage 6 asks before a fix that changes another feature's code.
11. **Cross-feature data** (D-46, D-52, D-59, S6-1, D-50): Stage 5 plans no import from another feature's `data/` or `hooks/`; a small parser is copied or the choice asked; a moved component goes to the fitting `src/components/` subfolder.
12. **Python number formatting** for a Dash page (D-48): one feature module reproduces `round(x, 2)` ties-to-even and float printing, tested at the ties (Stage 5 step 3).
13. **Review diff scope** (final review in `01-conventions.md`): the Stage 6 and Stage 7 V1 reviews exclude `docs/worklog` and the generated SDK.

Already covered before the second pass, not repeated: the engine-config disk cache (item 8), the 60-second mapping cache, build variables on the build line only, telemetry through a service (item 7), scoped tests (item 6).

**Not folded in:** `surface: web-page` (the validator's surface list is fixed; `dashboard` with a note instead); a script for `/_dash-dependencies` and Dash LR stubs; a `render_and_check.py` comparison of quoted literals with cited lines; the shared 401 rule itself, which belongs in Synapse's `synapse-conventions.md` or onestack. **Run-specific, second pass:** page design choices (D-41 403 message over the app-wide dialog, D-42, D-45, D-47, D-49, D-53, D-54), the Stage 6 rebase (D-36), no `e2e/screens` file (D-55, already "if Playwright exists" in Stage 6), and `code-review-fix`'s per-fix full run (covered by item 6).
