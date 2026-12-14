# Stage 1: Legacy page dossier

**0001:** Stage 1 (legacy side), 2a (existing evidence only), 3a. **Readiness:** draft-able with known gaps (procedure exists; unproven; first runs done on Feature Library and Locations, 2026-10-13, unscored; their feedback is folded into the procedure).

**The procedure is in `SKILL.md`, section "Stage 1: the legacy page dossier".** This file adds only how Stage 1 connects to the other stages. It does not restate or change the procedure.

## Inputs from Stage 0

- `scope.md`: page identity, views, sources and commits, the Lens store.
- Output folder: `<packet>/evidence/legacy/` (the default in the procedure's Inputs table). For a P1 POC case, the case folder.

## Outputs other stages read

| File | Read by | For |
| --- | --- | --- |
| `requirements.yaml` (`legacy-requirements/v0`) | Stage 3, Stage 4 | `LR-*`, `coverage.backend_operations`, `unknowns`, `constraints`, `state_vocabulary` |
| `00-page.md` | Stage 3, Stage 5, Stage 8 | Layers, shared surfaces, sources and commits |
| `surface-refs.yaml` | Stage 4, Stage 5 | Boundaries: a shared surface becomes an entry point, not built content; the `frame` reference maps to the project shell Synapse already draws |
| `self-check.txt` | G1 | The validator result |
| `nav-map-entry.yaml`, `03-navigation.md` | Stage 5, Stage 7 | Preconditions and variants become gates and states; parity walk paths |
| `lens-runs/` | Stage 3, Stage 5, Stage 8 | Handler chains, slot writers (P5 roles), C# members (disposition); `run-NN/prepare.json` has the commits, store, own components, and surfaces in machine-readable form. Deleted at the clean-up after G7; Stage 8 regenerates it with `prepare_page.py --page <definition>` at the pins ([README](README.md#packet-hygiene)) |
| `ledger.md` | Stage 9 | Lens gaps for the P1 tooling ledger |

## Gate G1 (DRAFT only)

Show the gate card with: LR counts by kind, coverage table and every uncovered item, every unknown with its reason, every `corrects` entry, the self-check result, and the manual check of formatting literals against their cited lines (`SKILL.md` step 9). A read-only page says so: "read-only page: no causes, no hidden pairs". The user accepts, or names LRs to fix. Once the skill scores 0 wrong on three diverse pages, G1 becomes the self-check alone.

## Guardrails specific to this stage

As written in the procedure: blind to the mock, `rg` in the shell with explicit paths, no live OneStream without in-session consent, no invented purpose for platform facts.

**Two evidence rules, decided 2026-10-13, that narrow the procedure's wording without changing its intent:**

- **Shipped-UI screenshots are legacy evidence.** Stage 1 may read the images in `C:\Users\bdegrieck\Downloads\SensibleAI Forecast Onestack Theme vCFH\uploads\shipped-ui-screenshots\` (the same 16 as in the older `SensibleAI Forecast vCFH` folder) by that explicit path, as `found_by: screenshot` evidence. Nothing else in the mock folder: no `*.dc.html`, no `*.html`, no `_ds/`, `onestack/`, or `screenshots/`, no listing or search of the folder root. Match a screenshot to the page by what it shows; if none shows the page, record that and move on.
- **Live OneStream with in-session consent.** When the user has consented in this session (a `consent` entry with `target: live_onestream` in `rollover-state.yaml`), Stage 1 may navigate `localhost:9000` read-only and record what it sees as `found_by: runtime` or `screenshot`, including opening a dialog and closing it with Cancel, following [../live-replay.md](../live-replay.md). Any control that writes (save, delete, create, import, run or queue a job) needs a write consent for the named test project.

**Write replay (user decision, 2026-10-14).** When G0 names a test project with write consent, Stage 1 replays every action path end to end (Save, Delete, job runs), cleans up, and finishes before G1, following [../live-replay.md](../live-replay.md#write-replay-stage-1). Any unknown only a write can settle goes on the G1 card with its planned write sequence. Run the replay in its own subagent that writes only `evidence/legacy/`; it may run beside Stage 2 ([file ownership](README.md#stage-map)).

## Reusing an existing package

A Stage 1 package from an earlier run (a P1 case folder) may be copied in and fixed up (below; Locations run 01), or used as prior evidence for a re-run (Features > Library run 02, the G0 Q4 choice).

**Re-run over a prior run** (same pins, newer skill): run prepare into `evidence/legacy/`, then port each prior LR whose cited lines still say the same thing, keeping its id and statement. Dossier lines hold between runs; own-facts lines move (`04-page-own-facts.txt` became `06-page-own-facts.txt`), so re-cite them by their text. Re-verify every guard in source. Apply the current rules in full, the scoped confidence rule included: they win over the upgrade rule below. To find behaviors the prior run missed, draft fresh stubs into a temporary copy of `lens-runs/` and run `draft_requirements.py --compare --draft <temp>/requirements.yaml` (plain `--compare requirements.yaml` compares the file with itself). Frame-chrome LRs from the prior run are dropped; list their ids in the frame LR's notes until the frame package exists.

- **Pins.** Record the store the package was built from as `pins.lens_store_used_by_stage1` in `rollover-state.yaml`. When it differs from `pins.lens_store` (another commit of any repo), re-check the facts the package cites from each differing repo at the pinned commit, or re-run prepare. Record which in `run/decisions.md`.
- **Upgrade to the current rules.** Run `scripts/render_and_check.py` (final mode) and fix only what it fails on, plus the shapes the rules have since changed: links between unknowns and LRs (`affects`, `unknowns`, `related_unknowns`), the surface shape (`entry: swapped_in`), and the frame (one `frame:` reference, no `chrome_surfaces`). Do not change statements, keys, or confidence, except where an unknown link forces a confidence. No Lens re-run unless the user asks. Add a row to the run log in `00-page.md` naming what changed.

## Gaps logged

- **Embedded web content has no deriver.** P3-OQ-11 says the Legacy Requirements cover Websmith content the page embeds; the procedure records it as `surface: embedded-web` with `runtime_only` unknowns, and the P2 Websmith Reader is not built. Stage 3 grades the backend needs of that content by hand; Stage 4 asks about any behavior it cannot see.
- **A whole Dash page has no script.** `legacy_kind: websmith-dash` runs the hand procedure in `SKILL.md` ([Websmith (Dash) page](../../SKILL.md#websmith-dash-page)); it ran once (AI Services Log run 03). No script extracts `/_dash-dependencies` or drafts LR stubs yet.
- **No check of quoted values.** `render_and_check.py` resolves citations but does not compare a quoted literal with the cited line; the formatting-literal check is by hand until it does.
- **No HTML Adapter (P1c).** Stage 2a renders do not exist; only screenshots already on disk count (`found_by: screenshot`).
- **No frame package yet.** Pages reference the Model Build frame (`FOR:1`) with `path: not built`; the frame's own Stage 1 run has not happened. Its dialogs (AI Services Log, Help, Settings, Consumption Groups, Restart, Job Progress) were written as page LRs in the Feature Library run 01 (LR-FLIB-70 to 75); run 02 dropped them and listed them in LR-FLIB-76's notes. They belong in the frame package once it exists.
- **Large "Read next" ranges.** A Q3 range can exceed the file-read limit (run 02: lines 502 to 837, 1 to 10 KB each). Index it first with `rg -n -M 230` over headings and effect kinds, then read by heading.
- **P5 facts missing.** `ParameterWrite`, `ParameterRead`, and `RefreshAction` (P5 Section 9.6) are not Lens facts; Stage 5 classifies roles by hand from `sai lens slots` and `trace` output.
