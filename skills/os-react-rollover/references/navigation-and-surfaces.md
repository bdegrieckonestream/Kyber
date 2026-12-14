# Navigation entry and shared-surface references

Sources: P1 Section 12 (legacy navigation map), Section 14 (shared surfaces), and the Case 3 worked entry (`p01-poc-case-3-feature-library/03-navigation.md`), which is the template for `03-navigation.md`.

**Precomputed per commit set** (in the store's `.solution-facts/` folder, [lens-and-scripts.md](lens-and-scripts.md#per-solution-facts-once-per-commit-set)): `navigation.md` (FSLT tree, each level's guards with message, condition, citation, and the navigation type that runs them; legacy `CheckNavigationRestriction*` callers; dashboard profiles) and `dialog-hosts.md` (host page families per dialog and swapped-in dashboard). Prepare copies the page's chain and surfaces into its summary and drafts `nav-map-entry.yaml` and `surface-refs.yaml` from them. All of it is `static`: re-verify each guard citation you keep.

## Navigation entry

### The user's columns (the Markdown view in `03-navigation.md`)

| Page ID | Page Name | Section ID (optional) | Section Name (optional) | Logged ways to get there |
| --- | --- | --- | --- | --- |
| `FOR:1.2.3` | Features | `FOR:1.2.3.1` | Library | From OnePlace: open the solution -> select a project -> Model Build tile -> if needed, pick a build and Confirm -> Configure -> Features -> (Library) |

- **Page ID:** `<solution>:<fslt location>` for FSLT pages; `<workspace>:<dashboard>` otherwise. Identity is stable; paths are derived.
- **Section** means a sub-page, view, or dialog inside the page (not the FSLT section). FSLT levels go in `hierarchy`.

### Kinds of things in a path (keep them apart)

| Kind | Example | A replay... |
| --- | --- | --- |
| Precondition | A project is selected and online | Establishes it, or checks it and stops |
| Conditional step | "Select Model Build if necessary" | Runs only when its condition holds |
| Optional step | Library (the default sub-page) | May be skipped |
| Navigation step | Click Configure | Acts on one control and checks where it lands |

**Failed-precondition outcomes:** `blocked` (a message, nothing moves), `redirected` (lands elsewhere), `variant` (target loads with another view). Blocked and redirected belong to a path; a variant belongs to the page. `failure: none` with `gates_steps: true` marks a condition that only decides whether steps run.

**Status per fact and per entry:** `static` (source only), `seen` (label or behavior in existing runtime notes or screenshots, locator and landing not recorded), `replayed` (a recorded run followed the path), `stale` (a cited line changed after the source commit). This skill writes `static` or `seen`, and `replayed` only for a step a consented live replay in this session clicked and landed as expected ([live-replay.md](live-replay.md)). A step taken over from an earlier document keeps `seen` only as `seen per <doc>` when the runtime notes behind it were not read.

### Guards: which one runs on which navigation

A guard counts for a path only if that path reaches it. For each candidate guard, find its caller and the dispatch function that reaches it:

- **With `fslt`:** FSLT runs only the guards of the level the request names. `Type=Section` runs the section's `NavigationRestriction`; `Type=InnerOption` the inner option's; `Type=Page` the page's (and skips the section and inner-option guards). Record the navigation type each guard runs on.
- **Legacy paths:** a guard reached only from a non-FSLT dispatch function (for example `OnNavigatePageOption` from a pre-FSLT button) goes under the entry's `legacy_paths`, with an unknown on whether any screen still reaches it. Do not put it on the primary path. (Locations: the case brief cited `CheckNavigationRestriction` for `0_Frame_FORCL`, which only the legacy function calls; the FSLT path runs `ConfigureInnerOptionDefinition.NavigationRestriction`.)
- **Platform path:** the guard sits in the handler of the step's task; record the step it belongs to.

**A worked entry already exists** (for example a case's `03-navigation.md`): reuse it, re-verify every precondition's guard citation in source, and spot-check the steps; record what you re-verified.

### `nav-map-entry.yaml` (nav-map/v0)

```yaml
schema: nav-map/v0
solution: { code: FOR, workspace: 'AIS SensibleAI Forecast (FOR)', sources: [{ repo: ais-for, commit: 1a9091931 }] }
profiles: [fslt]                  # optional; omit for a plain dashboard
entry_points:
  - { id: E-oneplace, kind: oneplace_dashboard, steps: [...] }
preconditions:
  - { id: C-project-selected, kind: state, failure: blocked, message: '...', source: 'path:line', status: static }
  - { id: C-build-choice, kind: state_and_data, failure: none, gates_steps: true }
  - { id: C-feature-generation-unlocked, kind: data, failure: variant }
pages:
  - id: FOR:1.2.3.1
    page: { id: FOR:1.2.3, name: Features }
    section: { id: FOR:1.2.3.1, name: Library, kind: sub_page }   # kind: sub_page | view | dialog | shared_surface
    hierarchy: [{ level: section, number: 1, name: Model Build }, ...]
    location: { framework: fslt, section: 1, inner_option: 2, page: 3, sub_page: 1 }   # optional
    root_dashboard: 0_Frame_FORCFLF
    atlas_key: null
    requires: [C-project-selected, ...]
    paths:
      - id: primary
        from: E-oneplace
        steps:
          - n: 4
            when: C-build-choice      # conditional; `optional: true` for skippable steps
            control: { kind: button, label: Confirm, accessible_name: '...', tooltip: '...' }
            dispatch: '{WSMU}{OnExecuteOption}{Option=OPModelBuildSelectionConfirmation}'
            lands: FOR:1.1.1
            source: ['path:line']
            status: static
        expect: { heading: Feature Library, params: { PC_PageContent_FSLT: 0_Frame_FORCFLF } }
    variants:
      - { when: 'not C-feature-generation-unlocked', shows: <dashboard>, chrome: { sub_page_buttons: hidden }, source: 'path:line' }
    guards:
      - { id: C-data-load-complete, runs_on: fslt_inner_option, function: 'ConfigureInnerOptionDefinition.NavigationRestriction', source: 'path:line' }
    legacy_paths:
      - { from: 'btn_C_ShowConfigureLocations_FORC', dispatch: '{WSMU}{OnNavigatePageOption}{option=0_Frame_FORCL}', guard: 'NavigationHelpers.CheckNavigationRestriction', reachable: unknown, unknown: U-14 }
    status: static
```

A shared surface gets `kind: shared_surface` and a `hosts:` list (host page and the step that opens it); a path to it is a host's path plus that step.

### Dash pages (`websmith-dash`)

A Dash page has no FSLT location, sections, or OneStream entry. Leave out `profiles`, `hierarchy`, `location`, and `root_dashboard`, and use these fields instead:

```yaml
pages:
  - id: XPF-DASH:/ai-services-log
    page: { id: XPF-DASH:/ai-services-log, name: AI Services Log }
    route: /dash/ai-services-log          # the Dash route on the engine, with the query it reads
    target_route: null                    # the Synapse route approved at G0, filled from rollover-state.yaml target
    paths:
      - id: from-onestream
        from: E-frame-dialog
        steps: [...]
entry_points:
  - { id: E-direct, kind: url, url: '<dash base>/dash/ai-services-log' }
  - { id: E-frame-dialog, kind: url_builder, builder: '<function that builds the URL>', args: [...], source: 'path:line' }
```

`url_builder` is an entry kind for any code that builds the page's URL (a OneStream frame dialog, a Synapse `dash-urls.ts` builder): record the function, the arguments it puts in the query, and its citation. The page's own controls are not navigation steps unless they change the route.

### Control kinds (platform first; FSLT is a profile)

| Kind | Platform primitive | Derived from |
| --- | --- | --- |
| `oneplace` | OnePlace Dashboards tree, dashboard profiles | `Application Workspaces/Dashboard Profiles/*.xml` (partial), runtime |
| `ui_action` | `selectionChangedUIActionType`: Redraw, Refresh, CloseDialog, the OpenDialog family; with `dashboardsToRedraw/Show/Hide`, `dashboardForDialog` | XML attributes, C# builders |
| `navigation` | `selectionChangedNavigationType`: OpenFile, OpenPage, OpenWebSite; with `selectionChangedNavigationArgs` | XML attributes (not yet Lens facts) |
| `server_task` | A task string whose handler writes a slot, overrides navigation, or launches a dialog | Lens join and effects |
| `parameter` | A combo, radio, or grid whose bound parameter names an embedded dashboard | View-state search |
| `fslt_section_tile`, `fslt_left_rail`, `fslt_page_button`, `fslt_sub_page_button` | `NavigateSolution` with `Type` Section, InnerOption, Page, Home | FSLT profile |

**FSLT notes:** a `Type=Page` request without `SubPageNumber` shows the first sub-page; the default tooltip is `"{Name} Page"`. Do not verify a path by replaying a `NavigateSolution` string: `Type=Page` skips the section and inner-option guards.

**Handler overrides:** a handler can replace the UI action or navigation through `XFSelectionChangedTaskResult` (`ChangeSelectionChangedUIActionInDashboard`, `ChangeSelectionChangedNavigationInDashboard`); read the handler of every step that runs a task.

## Shared surfaces

A **surface** is a dialog or embedded dashboard a host opens through an action or swaps in on a condition. It is **shared** when any of these holds:

1. Reachable from more than one page (count hosts over the solution index: dialog launches, `dashboardForDialog`, slot writes).
2. Defined in a framework repo or another solution's workspace or maintenance unit (source repo or content hash; never a name prefix).
3. Assigned to another case by a person (Atlas or case list).

Edges: sample code (for example FSLT `Example/`) is not a host; identity is the target dashboard, not the trigger; the frame and its chrome are not page surfaces (next section). A surface no signal marks stays inside the page as a view state (`dialog/<name>`).

**Entry kinds.** `offered`: the user opens it through a control (a dialog, an embedded swap from a button); one `offers` LR. `swapped_in`: the page replaces its own content with it on a condition, with no control (the null-data filler `0_FrameNullDataLowDatapoints_FORND` that four FOR pages swap in through `NavigationLocationOverride` when feature generation is locked); one `enforces`, `shows`, or `handles` LR, no `offers`. A shared surface embedded inside a page-own dialog (the component workflow panel inside the Add generator dialog) is `offered` with `display.kind: embedded_swap` and the own dialog as `dialog_dashboard`.

### Known shared surfaces

Surfaces already known to be shared. Record a `surface_ref` and stop; Stage 4 never pairs their content, and Stage 5 maps them to an entry point.

| Surface | Where legacy shows it | What a host page rolls over |
| --- | --- | --- |
| xperiflow Dash job tracker, `<dash base>/dash/job-tracker/<job_id>` (user, run 02 D-61) | An iframe dialog a page opens after it queues a job (Features > Library: Auto Generate opens Job Progress) | Only when to show it (after the job is queued, with the returned job id) and the iframe URL, built from `dashBaseUrl` by the shared `jobTrackerUrl` in `src/features/forecast-project-layout/dash-urls.ts`. Not the tracker, and not the project shell's job progress bar |

A page action that opens a frame dialog for one of these (FSLT's `JPD_0_Frame_FSLT` frames the tracker) records the known surface's `surface_ref` with `entry: offered` and one `offers` or `causes` LR with its `boundary`; the frame reference stays as it is.

### The frame package (user decision, 2026-10-13)

Dialogs and controls that come with a page **frame** are not repeated in each page's package. On FSLT the frame is the section's layout: left rail, title bar, page and sub-page buttons, utility icons, progress bar, Build Statistics bar, and the dialogs they open (Model Build: AI Services Log, Help, Settings, Consumption Groups, Restart / Archive Build, Job Progress, the alternative pages, the job-progress iframe). Without a framework, the frame is the dashboard that hosts the page's root dashboard and the controls around it.

- **The frame gets its own package**, traced once with this same procedure: page id = the frame (`FOR:1` Model Build frame), own controls = the chrome, its dialogs = its `surface_refs`, its nav entry = how the section is reached. Default folder: `<synapse>/docs/worklog/{YYYY-MM-DD}-rollover-frame-{slug}/evidence/legacy/`. Its React counterpart is the project shell that already exists (`forecast-project-layout`), so Stage 4 uses it to check the shell, not to build pages.
- **Each page records one reference** to it, in `surface-refs.yaml` `frame:`, plus exactly one `shows` LR with `boundary: {owned_by: <frame package id>, scope: frame}`. The page's own settings of the frame (heading text, which sub-page buttons, panes hidden in a state) are the reference's `host_configuration`; the visible ones are also page LRs (for example a lock state that hides the header bar).
- Frame controls are not counted in the page's coverage, and their actions are dropped from the page's reading. If the frame package does not exist yet, write `path: not built` and add a line to `ledger.md`.

```yaml
frame:
  package: FOR:1/model-build-frame        # frame package id
  path: not built                          # or the frame package folder
  host_configuration:
    - { name: DetailPageName, value: 'Location Configurations', source: ['path:line'] }
    - { name: ShowHeaderBar, value: false, when: feature-generation-locked, source: ['path:line'] }
  host_lr: LR-LOC-50
  evidence: ['FSLT/src/Services/SolutionLayoutService.cs:954-963']
```

### `surface-refs.yaml`

Record only how the host opens and displays the surface, never its components, handlers, messages, or internal states. Read the opening handler only far enough to list what it reads from the host.

```yaml
schema: surface-refs/v0
host: FOR:1.2.2
frame: { ... }                         # see above
surface_refs:
  - surface: FW-FSLT:dlg_AIServicePageDialog_0_Frame_FSLTZ   # Atlas id, or root dashboard until one exists
    entry: offered | swapped_in
    shared: true | unknown (one page indexed)
    signals: [1, 2]
    signal_evidence: 'host count and how it was found (store extract "Dialog hosts", rg over src)'
    opened_by:
      component: { kind: icon button, label: null, tooltip: '...', accessible_name: null, position: 'bottom utility row, 2nd' }
      task: { type: ExecuteDashboardExtenderBusinessRule, raw: '{...}{OpenDialog}{Name=...}', resolved: '{WSMU}{OpenDialog}{Name=AISServicesLog}' }
      source: ['path:line']
    display: { kind: dialog | embedded_swap | navigation, ui_action: OpenDialogWithNoButtons, dialog_dashboard: '...' }
    inputs:
      task_args: { Name: AISServicesLog }
      parameters_from_host: none           # ModifiedCustomSubstVarsForLaunchedDashboard, bound parameters
      session_state: none                  # selected project, build, ...
      host_configuration:                  # factory or constructor arguments, workspace parameters
        - { name: showRoutines, value: false, source: ['path:line'] }
    available_when: { states: [projects-present], role: 'no guard' }
    guards:                                # in check order; replaces available_when.message_on_fail
      - { condition: 'pipeline running, queued, or complete', outcome: blocked, message_on_fail: '...', source: 'path:line' }
      - { condition: 'no packages', outcome: blocked, message_on_fail: 'No Feature Packages found ...', source: 'path:line' }
    after_close: { host_action: nothing, result_to_host: none }
    extension_hooks:
      - { hook: 'OnUpdateDashboardParams', source: 'path:line', used_by_host: false }
    evidence: ['path:line']
    confidence: static | observed | inferred   # or per field: { opened_by: observed, inputs: static }
    host_lr: LR-HOME-70                    # the LR carrying the boundary
    dossier: none yet | <path>             # the surface's own package
```

An `offered` surface has one `offers` LR on the host with `boundary: {owned_by: <surface>, scope: entry-point}`; a `swapped_in` surface one non-offers LR with that boundary. Guard outcomes are `blocked`, `redirected`, `variant`, or `none`. A surface with no dossier of its own gets a line in `ledger.md`.
