# Stage 2: Mock requirements (blind to legacy)

**0001:** Stage 1 (mock side), 2b, 2c, 3b; P4 Mock Reader; DC-4, DC-9. **Readiness:** draft-able with known gaps (no Mock Reader tooling; the `MR-*` format is new here). Ran once on Locations (2026-10-13) against the Aether v2 export, before the onestack export arrived.

## Purpose

Describe what the designed product does on this dashboard, as requirements, without ever seeing the legacy page. Log every hole in the mock (dead control, toast-only stub, unexpected result, missing screen) with where it is and how much it matters, and have the user settle the important ones before any requirement rests on them.

## The mock source (updated 2026-10-14)

**Prefer an onestack-themed export whenever one covers the page.** For Forecast pages that is the onestack folder the user supplied on 2026-10-14, which supersedes the Aether v2 export:

- **Folder:** `$env:ROLLOVER_MOCK_DIR` when set, else `$env:USERPROFILE\Downloads\SensibleAI Forecast Onestack Theme vCFH` ([SETUP.md](../../SETUP.md#the-mock-folder)).
- **Target export:** `SensibleAI Forecast v3 OneStack.dc.html`, plus a standalone screen file when one covers the page (for Locations, `location-map.html`, which the export embeds as an iframe at line 2954). `Forecast Analysis OneStack.dc.html` only for Forecast Analysis pages.
- **Design system:** `onestack/theme.css`, `onestack/onestack-ui.js`, `onestack/os-icon.js` (the export's bundled `@onestack/theme` and `@onestack/ui`). Read them only to resolve what a mock element is (a component, a variant, a token), never as requirements. `os-icon` names are OneStream's icon set, not Tabler; Stage 5 maps them by meaning.
- **Superseded, in the same folder:** `SensibleAI Forecast v2.dc.html`, `Forecast Analysis.dc.html`, and `_ds/` (Aether). Use them only when no onestack export covers the page; then the Aether rules below apply. The older folder `SensibleAI Forecast vCFH` (beside it in Downloads) is superseded the same way.
- **Not mock:** `uploads/` (including `uploads/shipped-ui-screenshots/`, the shipped legacy UI). This stage never opens, lists, or cites it.
- **The mock is the authority for layout, flow, states, labels, and the result of each action.** With the onestack export it also names the onestack component, token, and icon, which Stage 5 reads directly. Where its styling conflicts with a Synapse UI standard (for example, its light-blue selected row), the standard wins, recorded as a decision ([../synapse-ui-standards.md](../synapse-ui-standards.md#precedence)).
- **Aether fallback.** Aether is retired (0001 DC-4), so an Aether export says nothing about component choice; Stage 5 maps each element to onestack by function.
- **Swapping exports mid-rollover** is a source change (P3 9.11): it marks the affected `MR-*` and `R-*` Suspect.

## Blindness (structural, not by instruction)

Run this stage in a **fresh subagent** whose prompt contains only: the mock rows of `scope.md` (files, sha256, Synapse route, screen keys if the user named them, `page_id`, `key_prefix`), this file, [../browser-capture.md](../browser-capture.md), [../synapse-ui-standards.md](../synapse-ui-standards.md), and the output paths. This file carries the whole `MR-*` format; do not give it the legacy format reference or the stages README, whose examples are legacy pages. It must not read `evidence/legacy/`, the Lens store, `ais-for`, `ais-frameworks`, XBR, Websmith source, P1 case folders, the shipped-UI screenshots, or any `LR-*`. Search only the named mock files, with `rg` in the shell and explicit file paths. MC answers come from the user and are cited as a separate source (P4 7.5).

## Inputs

- `scope.md` mock rows: `{file, sha256}` per file, or `no mock`; and the `page_id` and `key_prefix` Stage 0 wrote. With no `scope.md`, write `page.id: null` and a `key_prefix` from the route's last segment, and confirm both at G2.
- The export and screen files, read by line range; never load an export whole.
- `_ds/` files, only to resolve names and tokens.
- A per-export clarification log from an earlier rollover, if one exists (OQ-21; none yet).

## Procedure

1. **No mock?** Write `00-mock.md` ("no mock for this dashboard", P3-OQ-8) and `requirements.yaml` with `no_mock: true` and no requirements. Record G2 as `skipped`. Stage 4 then treats every `LR-*` as Preserve, restyled with onestack tokens.
2. **Verify the files.** Recompute each sha256; a mismatch with `scope.md` stops the stage.
3. **Find the screens** for this dashboard in the export and any standalone screen file: `<sc-if>` screen flags, `go(screen, extra)` targets, tabs, modal and panel states (P4a). Map each to the Synapse route from `scope.md`. If no file carries the page, record "mock silent for this page" and treat it as no mock (step 1), with a HIGH clarification entry asking the user to confirm.
4. **Static read** (P4c): for every interactive element, its trigger, handler, result in the mock, and the expected result. Classify: `real`, `stub-with-claim` (toast text names a result), `stub-with-gap`, `dead`, `unexpected`, `style`. For each input, record its accepted values from the element itself: its type (`text`, `textarea`, `select` with its options, `checkbox`, `number`) and its constraints (`maxlength`, `required`, `pattern`, `min`, `max`). Record anything else that writes the input, such as a map click or a "fill from" button, separately as `writers: [{element, writes}]`. A writer's output is a subset of what the input accepts, never the definition of it. Write `interactions.yaml`.
5. **Design-system inventory** (P4e): for each region and element, the component and variant, tokens, icons, and anything hand-built or literal, resolved through the export's design-system files. Record it in the context package for Stage 5's mapping. Log entries only for elements whose function is unclear or that have no plausible onestack counterpart (a map, a chart type, a tree). With an Aether export, also log one standing entry, "mock is Aether; component choice is decided in Stage 5", not one entry per Aether component.
6. **Traversal** (P4 7.2): serve a copy of the mock folder without `uploads/` on `127.0.0.1` (the Cursor browser blocks `file://`), activate every element the static read found, diff state before and after, and capture each state into `renders/`, following [../browser-capture.md](../browser-capture.md) (document zoom, two captures per state, `scripts/cdp_png.py`). Stop the server afterwards. An element found statically but not reachable is a finding. If no browser is available, say so in `00-mock.md` and continue static-only.
7. **Clarification log** (`clarifications.yaml`, P4 7.4): one entry per stub-with-gap, dead, unexpected, missing-screen, and unclear-function finding. Ids are `CL-{PAGE}-{n}`; answers are `MC-{n}`. **Missing screens:** check the mock for each of loading, empty, load error, write error, read-only, permission denied, destructive confirm, and delete of an item in use; each one not drawn is an entry. **Frame:** the app chrome around the page (navigation, top bar, global toasts) is the frame; its controls are not page items or entries, as in Stage 1. Each entry has `location` (breadcrumb in on-screen words, mock anchors, Synapse route, outlined screenshot), `severity` (HIGH, MEDIUM, LOW by what a wrong guess breaks; primary action decided by its effect, P4-OQ-1), `observed`, `intended`, `question`, `recommendation`, `confidence`, `status: open`. Every entry carries a recommendation. **For a control with no defined behavior (`dead`, or a `stub-with-gap` whose result the mock neither draws nor states), the recommendation is "remove it"**; never invent a behavior for it ([../synapse-ui-standards.md](../synapse-ui-standards.md#dead-mock-controls)). **A recommendation never narrows an input below what the element accepts.** For a free-text input, recommend free text and treat narrower writers as assists. When what a value means is unclear, recommend "unknown; settle in Stage 4 against legacy and the backend" with `confidence: low`, not a guess. Sample and seed values are not evidence of what an input accepts.
8. **Context package** (`context-package.md`, P4g): navigation, layout tree per state (regions, layout pattern, the components with their function in plain words), the interaction inventory, the log slice, and the data shape marked illustrative. List **shared mock components**: a mock file or component used by more than one screen (an embedded map used by three screens), with the screens that use it.
9. **G2 Mock review** (gate card below). The user answers entries; each answer becomes `MC-n` on the entry (`resolved`, `provisional` "pending design" or "pending Stage 4", `defaulted`, `deferred` for MEDIUM, `carried-over`).
10. **Derive `MR-*`** into `requirements.yaml` (format below) from the package and MC answers. One behavior per MR, EARS, the mock's own nouns in keys, every quoted UI string in `literals`, toast-only claims as `confidence: stated-not-drawn`, citations of `MC-n` where an answer was used. Write behavior and layout, not component names (`shows a sortable list`, not `uses Aether DataGrid`); component names go in `notes`.
    - **Quoted text with a variable part** uses a named placeholder (`"Created {name}."`), and spells out each plural form (`"1 item"`, `"{n} items"`), never `"item(s)"`: later stages treat quoted text as literal.
    - **Before G2 (single-pass runs).** When the user wants the whole package in one pass, step 10 may run before G2 as a draft (`status: draft-pre-G2`). Statements describe the mock as drawn. An MR that rests on an open entry lists it in `clarifications` and is `inferred`. After G2, regenerate only the MRs in the answered entries' `affects`.
11. **Coverage and self-check.** Coverage header over the P3 9.3 mock inventory: screen states, controls with a handler, logic functions reached, text promises. Every item maps to an MR or is uncovered with a reason. Run `python <skill>\scripts\check_mock_requirements.py <packet>\evidence\mock`: it checks the format below, cross-checks `clarifications.yaml` and `interactions.yaml` both ways, and renders `02-mock-requirements.md`. Fix and re-run until it reports 0 problems; put the result line on the G2 card. Record decisions the agent took in `run/decisions.md`, or, while Stage 1 runs in parallel, in `evidence/mock/stage2-decisions.md`, merged at G2 ([file ownership](README.md#stage-map)).

## `MR-*` format (`mock-requirements/v0`)

It mirrors the legacy requirement format so Stage 4 compares like with like, but everything Stage 2 needs is here:

- **Header:** `schema: mock-requirements/v0`, `page: {id, name, key_prefix, route, route_source}` (id and prefix from `scope.md`), `written_blind_to_legacy: true`, `sources: [{name: mock, file, sha256, exported}]` (plus `{name: mc}` for the user's answers), `file_aliases` (short names for the mock files), `design_system: {name: onestack, version}` (`aether` for an Aether fallback), `screens`, `state_vocabulary` (named by the visible condition, with an optional `render`), `given_vocabulary` (data and role conditions), `coverage`, `unknowns`, `no_mock`, `status`.
- **Per MR:** `id` (`MR-{PAGE}-{n}`), `key`, `kind`, `effect` (on `causes`), `statement`, `states`, `given`, `literals` (`[{text, role, verbatim: true}]`), `examples` (`[{given, when, then}]`), `evidence` (`{source, file, screen, handler, lines, found_by: static | traversal | mc}`), `confidence` (`observed`, `inferred`, `stated-not-drawn`; the last two need `notes`), `presentation` (`shows` only), `notes`, `mc_refs`, `clarifications` (open `CL-*` the MR rests on or sits next to; each entry's `affects` lists the MR back), `unknowns` and `related_unknowns`.
- **Kinds:** `shows` (what the user sees), `offers` (what the user can do), `enforces` (what rule stops or shapes an action), `causes` (what changes outside the view; `effect: backend | session | navigation`), `handles` (empty, failed, or no-selection edges). One behavior per MR.
- **Keys:** `{key_prefix}.{entity}.{operation}[.{facet}]`, kebab-case, the mock's own nouns. Operations are a closed list: `list`, `view`, `select`, `filter`, `search`, `sort`, `page`, `create`, `edit`, `delete`, `archive`, `toggle`, `run`, `export`, `navigate`, `validate`, `lock`, `empty`, `error`, `load`, `copy`, `refresh`, `open`, `cancel`, `confirm`. At most one facet; prefer `error`, `empty`, `success`, `selection`, `save`, `default`, `prefill`. (key, kind) is unique; a `validate` key has `applies_to`.
- **Never present** (legacy-only fields): `hidden`, `quirk`, `introduced_in`, `naming`, `layer`, `boundary`.

A neutral example:

```yaml
  - id: MR-ORD-7
    key: orders.order.delete.success
    kind: causes
    effect: backend
    statement: 'WHEN the user confirms Delete, THE SYSTEM SHALL remove the order from the list and show "Deleted {name}.".'
    states: [list-populated]
    literals: [{ text: 'Deleted {name}.', role: message, verbatim: true }]
    evidence: [{ source: mock, file: APP, screen: orders, handler: confirmDelete, lines: '2210-2231', found_by: static }]
    confidence: stated-not-drawn
    notes: 'The toast text names the result; the mock draws no list after it.'
    clarifications: [CL-ORD-4]
```

## Outputs

`evidence/mock/`: `00-mock.md`, `interactions.yaml`, `clarifications.yaml`, `context-package.md`, `renders/`, `requirements.yaml`, `02-mock-requirements.md`.

## Gate G2 (0001 Stage 2c, inside this stage)

Gate card: the log sorted by severity, each entry with its breadcrumb, screenshot, and recommendation, and the `check_mock_requirements.py` result. Every HIGH resolved or provisional; MEDIUM resolved or deferred to G4; LOW acknowledged in bulk. Step 10 does not start until G2 is approved, except as the draft described in step 10. A delegated or unattended run may take the recommendation only for presentation entries and for controls with no defined behavior (which are removed); record each as `defaulted`. It never takes it for an entry about what a value means or what an input accepts: record that entry `provisional` ("pending Stage 4"), for Stage 4 to settle against legacy and the backend. MR completeness (step 11) is a self-check, not a gate.

## Tools

`rg` and the Read tool by line range on the named mock files only; the Cursor IDE browser on the served copy (not a OneStream server); `scripts/check_mock_requirements.py`, `scripts/cdp_png.py`; a structured question per HIGH entry.

- **Line numbers** are LF line numbers as `rg -n` prints them. PowerShell's `Measure-Object -Line` reports fewer lines on a large export (9,500 against 9,703).
- **PyYAML** is not in the default Python. The scripts fall back to `%TEMP%\pyyaml-rollover`; install it there with `python -m pip install --target "$env:TEMP\pyyaml-rollover" pyyaml`.
- **Time.** The first run took about 72 minutes, 34 of them in the traversal, mostly browser workarounds; with [../browser-capture.md](../browser-capture.md) the second session captured seven states in about 5. Shell calls cost 7 to 35 s each, so batch them.

## Guardrails

- Blind to legacy (above), including the shipped-UI screenshots in the same folder.
- Mock data is illustrative: field presence counts, values do not. A seed value never shows what an input accepts.
- Do not map components to Synapse here; inventory them for Stage 5.

## Gaps logged

- **No Mock Reader (P4).** The static extractor, classifier, traversal, and whole-mock index are not built; this stage does them by hand per dashboard.
- **Aether fallback.** The onestack export (DC-4) now exists for Forecast pages. A page it does not cover falls back to Aether: intent-only use of the mock plus per-element mapping in Stage 5, with no Aether-to-onestack table built.
- **`MR-*` format is new.** P3 Appendix B gives a template, not a frozen schema. Chosen: mirror the adopted LR v0 format minus legacy-only fields.
- **Where the per-export log lives (OQ-21).** Until decided, the slice stays in the packet; nothing is carried over between rollovers.
