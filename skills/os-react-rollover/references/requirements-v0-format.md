# Legacy requirements v0 format (`requirements.yaml`)

**Adopted 2026-10-13 (user decision):** the 25 proposed v0 decisions in Case 1's `04-legacy-requirements-p3.md` Section 7 are the v0 format. Revise them when a case proves one wrong, and record the change in the P3 doc. Decision numbers below (D1 to D25) refer to that list; P3 refers to `p03-requirements-synthesis-consolidated-requirements.md`.

**Extended 2026-10-13 (user decision, after the first two Stage 1 runs):** `page.sub_pages`, `sources[].path_base`, `path_aliases`, `given_vocabulary`, `baseline: null`, unknown `status` and `resolution`, the scoped confidence rule (`unknowns` against `related_unknowns`), and the `frame` boundary scope. Marked "(ext)" below. Not yet recorded in the P3 doc.

`requirements.yaml` is the source of truth. `01-legacy-requirements.md` is rendered from it by `scripts/render_and_check.py` and never edited by hand.

## File skeleton

```yaml
schema: legacy-requirements/v0
page:
  id: FOR:1.2.2                     # nav-map page id (FSLT location or <workspace>:<dashboard>)
  name: Locations
  key_prefix: locations             # first key segment; replaces the dropped `view` field (D23)
  sub_pages:                        # (ext) one page id, several FSLT sub-pages or views
    - { id: FOR:1.2.2.1, name: View Selected, default: true }
    - { id: FOR:1.2.2.2, name: View All }
written_blind_to_mock: true         # P3 V12
sources:                            # D16, D21 misfit M21: any repo, no fixed product fields
  - { name: solution, repo: ais-for, commit: 1a9091931, dirty: false }
  - { name: frameworks, repo: ais-frameworks, commit: 45798b16 }
  - { name: xbr, repo: xperiflow-business-rules, commit: b3854e00, dirty: false }
  - { name: lens, schema: lens-facts/0.1, store: <store folder>, run: lens-runs/run-01 }
  - { name: case-evidence, repo: synapse, commit: faea9c7, path_base: '<folder evidence paths are relative to>' }   # (ext)
path_aliases:                       # (ext) short prefixes for long evidence paths
  LOC: 'src/Navigation/Pages/2 - ModelBuild/1 - Configure/1 - Location'
baseline: null                      # D13; null when no release diff was done (then no introduced_in)
layers:                             # P1 Section 13.4
  platform: applied
  adapters:
    - { name: fslt, applied: true, evidence: 'LocationsPageDefinition implements IPageDefinition (path:line)' }
    - { name: fdf, applied: false, evidence: '...', scope: 'page folder and the handlers its own bindings reach' }
  solution_notes: none              # adapter names are open: a Dash page uses websmith, dash-gantt, ...
state_vocabulary:                   # D14: view states only, named by the visible condition
  - { id: locations-present, condition: 'the grid has at least one row', source: 'path:line' }
  - { id: dialog/location-editor-add, condition: 'Location editor open from Add' }   # D23: a non-shared dialog is a state
given_vocabulary:                   # (ext) every `given` id; nav precondition ids are declared here too
  - { id: pipeline-complete, text: 'the build''s Pipeline activity status is Completed' }
coverage: { ... }                   # see "Coverage"
constraints:                        # D21: not behaviors, not counted by V1
  - { id: CN-1, text: '...', tag: implementation | non-functional | provenance }
unknowns:                           # D22
  - { id: U-1, question: '...', reason: write_value_runtime, affects: [LR-LOC-23], source: 'path:line',
      status: open, resolution: null, declined: null }   # (ext) status open | resolved; declined: why a live check was not made
requirements:
  - { ... }                         # see "LR fields"
```

Evidence `path` is relative to its source's repo root, or to `path_base`, or starts with a `path_aliases` key.

**Adapters.** `layers.adapters` takes any name. The OneStream ones are `fslt`, `fsl`, `fdf`, and `xbr`; a Websmith (Dash) page names its own (`websmith`, `dash-gantt`), each with its evidence.

### Runtime notes

`found_by: runtime` evidence that is not a screenshot lives in numbered lines in the package, by default `capture/live-sweep.md` (one observation per numbered line: state, what was seen, the request when it matters). Declare a source `{ name: live, path_base: '.' }` and cite `{ source: live, path: capture/live-sweep.md, lines: '12-14', found_by: runtime }`. The self-check resolves the lines like any other citation.

## LR fields

| Field | Required | Values and rule | From |
| --- | --- | --- | --- |
| `id` | yes | `LR-{PAGE}-{n}`; stable label, not an order | P3 9.2 |
| `key` | yes | `{key_prefix}.{entity}.{operation}[.{facet}]`; see "Key grammar" | P3 9.4, D5 to D8 |
| `kind` | yes | `shows`, `offers`, `enforces`, `causes`, `handles`; see "Kinds" | P3 3.1 |
| `effect` | on `causes` | `backend` (default), `session`, `navigation` | D4 |
| `statement` | yes | One behavior, EARS: `WHEN ... THE SYSTEM SHALL ...`, `WHILE ...`, `IF ... THEN ...` | P3 3.1 |
| `states` | yes | Ids from `state_vocabulary` only | D14 |
| `given` | no | Ids from `given_vocabulary` only (data, role, nav preconditions) | D14 (ext) |
| `literals` | when the statement quotes UI text | `[{text, role: message \| label \| tooltip \| title, verbatim: true}]`; a variable part is a named placeholder (`{name}`), and each plural form is spelled out, never `item(s)` | D11 |
| `examples` | no | `[{given, when, then}]`; carried into `R-*` acceptance criteria later | D1 |
| `derived_from` | yes, at least one | `[{type: lens-fact \| manual-read \| constraint \| unknown, ref}]`; a `lens-fact` ref is `<run file>:<line>`; `manual-read` names file and lines. No `fr`/`ac` entries | D2 |
| `evidence` | yes | `[{source, path, lines, found_by, fact, layer}]`; `source` is a `sources[].name`; `lines: null` for an image; `fact` required when `found_by: lens`, written as the effect kind, key, and value as the dossier prints them; `layer` is `platform`, `adapter:<name>`, or `solution` | D16, P1 13.4 |
| `found_by` | in evidence | `lens`, `manual` (source read), `runtime` (written run notes or a consented live run), `screenshot` (an image) | D16 |
| `naming` | yes | `semantic` (an adapter or note supplied the purpose) or `structural` (platform names only; never invent a purpose) | P1 13.4 |
| `confidence` | yes | `observed` (a fact backs the statement), `inferred` (gap filled; reason in notes); see "Confidence" | P3 9.2, D22 |
| `hidden` | yes | `true` when the trigger or the effect cannot be seen on screen | D15 |
| `quirk` | yes | `false` or `{target: rule \| outcome \| literal \| edge, reason}` | D12 |
| `introduced_in` | no | `<branch>@<commit>`; split the LR if only part is new | D13 |
| `rule_group` | when one guard repeats across operations | shared id; still one LR per operation | D9 |
| `applies_to` | on `validate` keys | `[create, edit, copy, ...]` | D10 |
| `boundary` | when another page, case, shared surface, or the frame owns the content | `{owned_by: <surface, page, or frame package id>, scope: entry-point \| frame}` | D18 (ext) |
| `surface` | yes | `dashboard` (default), `embedded-web`, `platform-chrome`. A Websmith (Dash) page is `dashboard` throughout, with a header note; `embedded-web` is web content inside a OneStream page | D19 |
| `presentation` | no, `shows` only | `true` for layout and tooltips; match status Restyled | D20 |
| `unknowns` | when the statement rests on one | `[U ids]`; see "Confidence" | D22 (ext) |
| `related_unknowns` | no | `[U ids]` next to the behavior that do not change what the statement says | (ext) |
| `corrects` | when evidence contradicts an upstream doc | `{ref, how}`; rendered in its own section | D17 |
| `notes` | no | Free text; order details that do not change what the user sees (D25) | |

Dropped: `view` (D23), the `in_flight` boolean (D13), free-string evidence (D16), hand-added `source` (D2).

## Confidence (scoped rule, ext)

The old rule ("any unknown forces `inferred`") marked a runtime-observed behavior inferred because of a question next to it (LR-FLIB-44: the Add dialog creates a workflow instance, observed; what Cancel does to it, unknown). The rule is now per statement:

- `unknowns` lists the unknowns **the statement rests on**: if it were answered differently, the statement would change. Any **open** one forces `confidence: inferred`.
- `related_unknowns` lists open questions about neighboring behavior. They never change confidence; give each its own LR once answered.
- A **resolved** unknown (`status: resolved` with `resolution`) no longer forces anything.
- Every open unknown's `affects` lists LRs that cite it in one of the two fields.
- `observed` still needs a fact for every clause; a clause filled from absence of code or from a name is `inferred` with the reason in `notes`.

## Kinds (P3 Section 3.1)

| Kind | Answers | Typical Lens signal |
| --- | --- | --- |
| `shows` | What the user sees | Q7 components, Q2 slot values, Q10 table shaping, labels |
| `offers` | What the user can do | A bound control with a matched handler; a shared-surface opening |
| `enforces` | What rule stops or shapes an action | A guard with a `user_message` or a blocked path; user-visible order (D25) |
| `causes` | What changes outside the view | `job_post`, `xperiflow_call` writes, `onestream_db` writes, session or navigation writes |
| `handles` | What happens at the edges | Empty, failed, or no-selection branches |

One behavior per LR: "delete after confirming" is an `offers` plus an `enforces`. Every hidden `causes` LR has a paired `shows` or `handles` for its visible result, or a note saying there is none (D15).

- **A role or data condition that changes the view** (an accessibility group that swaps a chart for grids) is a visible state plus a `given` (`accessible-grids-shown` with `given: [accessibility-group-member]`).
- **Writes to another page's state** are hidden `causes` LRs whose `notes` name the reader page. **Another page reusing this page's data** (its parameter draws from this page's data set) is a constraint naming both.
- **Shared surfaces:** an offered surface has exactly one `offers` LR with its `boundary`; other entries to it (an automatic open after a job is queued) are `shows` or `causes` with the same boundary. A swapped-in surface has no `offers` LR: one `enforces`, `shows`, or `handles` LR with the boundary. The frame has exactly one `shows` LR with `scope: frame`. See [navigation-and-surfaces.md](navigation-and-surfaces.md#shared-surfaces).

## Key grammar

- Form: `{key_prefix}.{entity}.{operation}[.{facet}]`, kebab-case, for example `home.project.create.error`.
- **Operations (closed list, D5):** `list`, `view`, `select`, `filter`, `search`, `sort`, `page`, `create`, `edit`, `delete`, `archive`, `toggle`, `run`, `export`, `navigate`, `validate`, `lock`, `empty`, `error`, `load`, `copy`, `refresh`, `open`, `cancel`, `confirm`. `view` means "open a read-only surface".
- **Zero or one facet (D6).** Needing two means the entity is wrong: promote the noun to an entity.
- **Facet words (ext):** prefer these so the matcher sees the same word on every page: edges `error`, `empty` (D8); result `success`; sub-rules `selection`, `save`; `default` (default selection or value); `prefill`. Others are allowed, kebab-case, with the meaning in `notes`.
- **Edges (D8):** page- or list-level edges are operations (`home.project.empty`); edges of one operation are facets (`home.project.create.error`).
- **(key, kind) is unique per document (D7, V16).** A shared key with different kinds is allowed. Two rules of one kind on one operation take two facets (`edit` and `edit.selection`), not a shared key.
- Entities use the legacy side's own nouns. A noun used for two things is rejected (D5). Synonyms belong to the matcher, not to this skill.

## Coverage (P3 Section 9.3, D3, D24)

Page-scoped. Hand-count until the Lens counts per page (ledger row 54); say which counts are hand counts.

```yaml
coverage:
  counted_by: hand | lens
  view_states:          { count: 12, mapped: 12 }
  interactive_elements: { count: 39, mapped: 32, items: '...' }
  handlers_reached:     { count: 25, mapped: 23, items: '...' }
  backend_operations:   # D3: any client (REST, BRApi, SQL, jobs, named rules)
    - { id: BO-1, operation: 'PostJobsResourceAsync (ProjectCreation)', used_by: [LR-HOME-6] }
    - { id: BO-2, operation: 'GetProjectRoleAssignments', used_by: [], no_visible_effect: 'read on Edit open, never shown' }
  platform_side_effects: { count: 5, mapped: 5, items: '...' }
  embedded_web_content_reached: { count: 1, mapped: 0, note: 'URL only; content owned by P2' }   # D19
  shared_surfaces_referenced: { count: 8, note: 'referenced, not traced' }
  uncovered:
    - { item: 'Cancel in five dialogs', reason: 'dismiss with no other effect' }
```

**What counts as an interactive element:** every distinct control rendered in the page's own states and own dialogs, including platform chrome inside a component (a grid's header menu items, a BI Viewer's hover toolbar), each mappable to one `surface: platform-chrome` LR. Not the frame's controls: they belong to the frame package. A Cancel with no task goes to `uncovered` as a dismiss. A combo read only at Save is one element.

## Unknown reason codes

From the Lens: `write_value_runtime`, `no_dispatch_case`, `parameter_valued_key`, `trace_boundary` (depth, fan-out, not indexed), `unroutable`, extraction failures. From P1 Section 13.4: `named_rule_source_missing`, `vb_source_not_indexed`, `task_args_grammar_unknown`, `monolithic_extract_not_read`, `adapter_partially_detected`. Add `runtime_only` for behavior only a run can show.

## Rendered Markdown (`01-legacy-requirements.md`)

`scripts/render_and_check.py` writes it in this order: header (DRAFT banner, derived from, baseline, blind, layers, sub-pages, path aliases), Coverage, State vocabulary and given conditions, Requirements (grouped by `rule_group`), Frame, Shared surfaces referenced, Unknowns (with status), Corrections, Quirks, Constraints, Counts.

## Drafts (generated stubs)

`scripts/draft_requirements.py` (prepare runs it) writes the mechanical half of the file: header, `sources` with commits and paths, `path_aliases` (`PAGE`, `MU`, `RUN`), `layers` candidates, seeded `state_vocabulary` (own dialogs, one entry per distinct own-slot value in the view states) and `given_vocabulary` (navigation guard messages), coverage seeds, unknowns for page-owned Lens holes, and one LR stub per page heading, frame, sub-page switch, own binding, own user message (with its condition), own backend write, page-load swap, own dialog, and offered shared surface. Each stub carries:

- `draft: true`, a `statement` starting `TODO(draft):` that names the fact, and `notes` with `TODO(draft)` where a judgment is needed;
- a guessed `key` (`{key_prefix}.{page entity}.{operation}[.{facet}]`; rewrite it with the legacy side's nouns), a kind guess, literals from component text and tooltips or the message, `found_by: lens` evidence with the source line, and a `derived_from` dossier line.

Delete stubs that are not page behavior, split stubs with two behaviors, and add the LRs of the source-only pass (SKILL.md step 6), which have no stub. In the two test runs the stubs matched 70% (Locations, 32 of 46) and 52% (Feature Library, 39 of 75; 7 of the misses are frame chrome now out of scope) of the finished LRs; the misses were empty and error edges, defaults, session writes, accessibility variants, and platform chrome inside components.

## Self-check

Run `scripts/render_and_check.py <package> --partial --check-only` after each batch of about ten LRs: drafts are skipped (only duplicate ids are checked), whole-document rules (V17, unknown back-references, surface and frame LRs) only warn, and the remaining drafts are counted. The **final** run, `scripts/render_and_check.py <package>` ([lens-and-scripts.md](lens-and-scripts.md#scripts)), writes `self-check.txt` and also fails on:

- any `draft: true`, and any `TODO(draft)`, `TODO(agent)`, or `TBD` in `requirements.yaml`, `surface-refs.yaml`, `nav-map-entry.yaml`, `00-page.md`, or `02-optimal-context.md`;
- an evidence `path` and `lines` that resolve (through `sources[].path`, `path_base`, `path_aliases`, the package's `lens-runs/`, or `--repo-root <source>=<path>`) to a missing file or past its last line. A `found_by: lens` fact whose symbols do not appear within ten lines of the citation is a warning, and only a hint: the symbol may be a caller, a constant defined elsewhere, or an argument;
- an LR that cites an open unknown missing from that unknown's `affects` (the reverse of the `affects` check; the fix may be the `affects` list, not the LR);
- a `chrome_surfaces` list in `surface-refs.yaml` (replaced by one frame reference).

It fails on any of these as well:

- Required fields; `fact` on every `found_by: lens` evidence; evidence `source` in `sources`; `layer` present.
- `states` in `state_vocabulary`; `given` in `given_vocabulary`.
- (key, kind) unique; operations from the closed list; at most one facet; key prefix.
- Every quoted UI string in `literals` with `verbatim: true`.
- Confidence: an LR resting on an open unknown is `inferred`; every inferred LR has `notes`; every open unknown's `affects` cites it back; resolved unknowns have a `resolution`.
- Hidden `causes` with a pair or a note; `validate` keys with `applies_to`; `presentation` only on `shows`.
- Shared surfaces and the frame have their LRs as in "Kinds"; `host_lr` matches; guards have outcomes.
- V17: every backend operation has `used_by` or `no_visible_effect`; `used_by` and `affects` point at real LRs.
- V12: commits on solution, frameworks, and XBR sources; `written_blind_to_mock: true`.
- V11 holds by construction (the Markdown is rendered).

**Still manual:** every formatting literal (number, percent, duration, and date formats, placeholders, scale factors, nothing-found messages, cut-off rules) has its source expression quoted verbatim in the evidence `fact`, and the quote matches the cited line (SKILL.md step 9); every coverage inventory item maps to an LR or is in `uncovered` with a reason; no `naming: structural` LR states a business purpose; each hidden pair is the right one; each `corrects` entry is real. Record the manual checks in `00-page.md`.
