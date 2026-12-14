# Rollover stages: map, gates, packet, state file

The skill runs one rollover as ten stages. Each stage has its own file here. Stage numbers are the skill's own; the "0001" column maps each to the stages of `0001-dashboard-rollover-agent-workflow.md` Section 7.2, which is the design spine. Readiness per stage, and what Locations (the first end-to-end page) still needs, are in [readiness.md](readiness.md).

## Stage map

| Stage | File | Does | 0001 stages | Human gate after it |
| --- | --- | --- | --- | --- |
| 0 | [stage-0-intake.md](stage-0-intake.md) | Resolve the request to a page and views; scope card; packet; branch | 0 | **G0** Scope |
| 1 | [stage-1-legacy-dossier.md](stage-1-legacy-dossier.md) | Legacy page dossier and `LR-*`, blind to the mock (procedure in `SKILL.md`) | 1 (legacy), 2a (existing evidence only), 3a | **G1** Legacy review (draft-only) |
| 2 | [stage-2-mock-requirements.md](stage-2-mock-requirements.md) | Mock context package, clarification log, `MR-*`, blind to legacy | 1 (mock), 2b, 2c, 3b | **G2** Mock review (inside the stage, before `MR-*`) |
| 3 | [stage-3-backend-readiness.md](stage-3-backend-readiness.md) | Provisional Backend Readiness Plan: needs, five checks, rules, state, placement | P6 pass 1 (0001 Stage 1 contract index) | None; its cards go to G4 |
| 4 | [stage-4-reconciliation.md](stage-4-reconciliation.md) | Pair, classify, route; consolidated `R-*` with acceptance criteria; Loss Register; asks | 3c, 4 | **G4** Baseline (0001 Gate 1) |
| 5 | [stage-5-design-and-plan.md](stage-5-design-and-plan.md) | Target dossier, final backend plan, State and Event Plan, component map, routes, screen contract, impl tracker | 5, 6 | **G5** Plan (0001 Gate 2) |
| 6 | [stage-6-build.md](stage-6-build.md) | Backend lanes, data layer, UI, developer tests, blind QA design and authoring, convention loop | 5b, 7, 7b | **G6** Milestone checkpoints |
| 7 | [stage-7-verify-and-qa.md](stage-7-verify-and-qa.md) | Verifiers V1 to V5, parity, evidence, Verification Report, batch review, packet clean-up | 8 | **G7** Completion (0001 Gate 3) |
| 8 | [stage-8-pr-and-disposition.md](stage-8-pr-and-disposition.md) | C# disposition ledger, PR bodies, push and PR only on approval | 9 | **G8** Publish (per action) |
| 9 | [stage-9-flywheel.md](stage-9-flywheel.md) | Incidents to lessons, Lens and tooling ledger rows | 10 | None |

Stages 1 and 2 may run in parallel in separate sessions. Stage 3 may start once Stage 1 is approved; it needs Stage 2's `MR-*` before it finishes. Everything else is sequential.

**File ownership while stages run in parallel.** The coordinator (or the Stage 1 session when there is none) owns `rollover-state.yaml`, `run/decisions.md`, `run/checkpoints.md`, and `run/incidents.yaml`. Stage 2 writes only `evidence/mock/`, with its decisions in `evidence/mock/stage2-decisions.md` (D-ids from a block the coordinator assigns), merged into `run/decisions.md` at G2 and deleted at clean-up. A live-replay subagent writes only `evidence/legacy/`. Every other parallel lane gets its owned paths named when it starts.

## Gates

A gate is a human approval recorded in `rollover-state.yaml` with the user's words. No stage starts until the gate before it is approved.

| Gate | Approves | Blocked while |
| --- | --- | --- |
| G0 Scope | Scope card: page, views, `legacy_kind`, the Synapse route found in `project-nav.ts` (or a route outside it the user approves), sources and commits, mock files, run mode, stop points, branch and worktree, Jira key, live-OneStream consent and the named test project for Stage 1's write replay | Identity ambiguous; no `project-nav.ts` entry for the page and no user-approved route outside it |
| G1 Legacy review | The legacy package: unknowns, coverage holes, corrections. Exists only while Stage 1 is DRAFT; becomes the automated self-check once three pages score 0 wrong | Self-check fails; an uncovered item has no reason |
| G2 Mock review | Every HIGH clarification entry resolved or provisional ("pending design"); MEDIUM resolved or deferred to G4; LOW acknowledged in bulk (0001 Stage 2c, P4 7.4) | Any HIGH entry open |
| G4 Baseline | Baseline sign-off and Loss acceptance (P3 9.10); every ask answered; Gate 1 cards from Stage 3 (rule class Decision, proxy or relocate, consumer risk, waivers, true spikes); P5 Unknown roles and preference calls; "pending design" confirmations; deferred MEDIUM entries | Any open ask (in a delegated run, only for the `R-*` it pauses); any Uncovered item; validator fails |
| G5 Plan | Design doc with the screen contract, State and Event Plans, final Backend Readiness Plan, impl tracker with Delivery Plan and stop-after marks, new dependencies with an ownership reason | Any `R-*` not traced to a design section; any need without a lane or waiver |
| G6 Checkpoints | Each stop-after mark: continue, fix with notes, or stop (0001 P12) | Checks for that point fail |
| G7 Completion | Verification Report attention list, evidence, every provisional decision reviewed (batch review), Completion sign-off (P3 9.10) | Any `R-*` below Verified without a waiver; any Suspect; any provisional decision; any loss accepted only by delegation |
| G8 Publish | Each external action separately: push a branch, open a draft PR, dispatch `spec-sync.yml` | Not given in this session |

**Asks are never provisional.** P3's `ask` route and its `always_ask` outcomes (drop, defer, result change, including narrowing what an input accepts) go to the user in every mode (DC-11d). The agent pauses only the requirements an ask affects.

**Delegation covers gates, not asks (DC-11d).** When the user delegates approval ("proceed without my approval"), the agent may pass gates for them, and nothing more. A delegated run never answers an ask that drops, defers, or narrows a requirement, or changes its result: it flags the ask in `asks_open`, pauses only the requirements it affects, and goes on with the rest. At G2 it may take the recommendation only for presentation and dead-control entries ([stage 2](stage-2-mock-requirements.md#gate-g2-0001-stage-2c-inside-this-stage)). The Stage 4 skeptic pass still runs. A loss accepted only by delegation blocks G7.

**Before an unattended run, ask for the asks in one batch.** When the user delegates so the run can go on without them (overnight), put every open ask to them first, in one message with its Where to answer list, and start once they answer or say to go on without. In run 02 the delegation came while 15 G4 asks were open, and 44 of 55 `R-*` stayed paused through G7. A paused area renders as [Stage 4 says](stage-4-reconciliation.md#delegated-runs). Record in `delegation` the gates covered and `asks_not_covered`.

**Decisions come from the packet.** Every stage reads decisions from `rollover-state.yaml` and `run/decisions.md` (and the register's G4 decisions once they exist), never from the recommended defaults in [readiness.md](readiness.md), which were written before any run.

**Search with `rg`** in the shell and explicit paths, never the Cursor Grep tool, in every stage: it can ignore the path and search every workspace root, mock folders included.

**Run modes.** 0001 P12 defines check-ins and full autonomy. While this skill is DRAFT, run check-ins only: G0 to G8 are all stops. Full autonomy (G1, G2, G4, G5, G6 provisional except asks; G0, G7, G8 human) is enabled only after three rollovers finish end to end.

**Exception stops** (both modes): a HIGH finding survives one fix attempt; the convention round budget is spent; a dispute has no arbiter; a true spike (P6 step 5); an L1 DataFlow lane (needs `ods item push`, which this skill never runs); live OneStream needed without in-session consent, or a live OneStream write (save, delete, create, import, run or queue a job) without its own approval; any push, PR, or workflow dispatch; a requirement that seems to need a route that neither `project-nav.ts` nor the G0-approved route gives.

## Gate card

Every stop shows the same card, in chat and appended to `run/checkpoints.md`:

```markdown
### G{n} {name}: {page} ({date})
**Produced:** {files, with counts}
**Checks:** {each check, pass/fail}
**Asks open:** {D-ids, or none}  **Provisional decisions:** {count}
**Approving means:** {what the next stage will do with this}
**A bare "continue" covers:** {the gate and the recommended presentation entries}; **still needs its own answer:** {drops, deferrals, narrowings, writes, by id}
**Answer:** continue | fix with notes | stop
**Where to answer:**
- [{file}]({absolute path}) (lines {a} to {b}): {open ids}. Blocks G{next}: {ids}. Can wait for G{m}: {ids}
```

"Fix with notes" creates an incident in `run/incidents.yaml` and a draft lesson (0001 P10).

**Where to answer** ends every gate card and every chat message that asks the user for input. One line per file that holds an open question (`scope.md`, `evidence/mock/clarifications.yaml`, the `unknowns:` in `evidence/legacy/requirements.yaml`, `run/decisions.md`, `contracts/backend-readiness.md`, `run/incidents.yaml`), as a clickable link, the open ids in it, and which block the next gate and which can wait. Blocking ids first: they are the minimum set to answer now. In Features > Library run 02 the questions were spread over four files and the chat named none of them.

**Links in chat.** Link the absolute path with no `#anchor`, and give the location as text after the link: `[scope.md](C:\...\scope.md) (lines 31 to 37): Q1`. Cursor chat does not resolve a heading anchor on a local file link, and it opens no file outside a workspace folder, so the packet's worktree must be one (Stage 0 step 7). Anchors stay fine inside packet files, where links are relative. In AI Services Log run 03 the G0 card linked `scope.md#decisions-g0-asks-for` in a worktree that was not a workspace folder, and the click did nothing.

**One-word answers.** "proceed" or "continue" approves the gate and the recommendations the card lists under "covers". It never approves a drop, a deferral, a narrowing, or a live write; ask for each of those by id (run 02 G2, D-35).

## Packet layout

One packet per rollover, on the rollover branch, in the Synapse worktree created at G0:

```
<synapse-worktree>/docs/worklog/{YYYY-MM-DD}-rollover-{page-slug}/
  .gitignore                        image and video types (see No media in git)            S0
  index.md                          worklog index (core-al-agents-worklog)                 S0
  rollover-state.yaml               stage status, gate approvals, pins, run mode           S0, every stage
  scope.md                          confirmed scope card                                   S0
  run/
    decisions.md                    every decision, asked or logged, every stage (P3-OQ-15) S2-S7
    checkpoints.md                  gate cards and verdicts                                every gate
    incidents.yaml                  IN-n (0001 P10)                                        any
    lessons.yaml                    LL-n drafts until OQ-24 picks a durable home           S9
    pr-body-*.md                    drafted PR descriptions                                S8
  evidence/
    legacy/                         the Stage 1 package, unchanged (see SKILL.md)          S1
    mock/                           blind mock side                                        S2
      00-mock.md                    export file, sha256, screens, onestack version, blind banner
      context-package.md            P4g
      interactions.yaml             P4c inventory
      clarifications.yaml           P4d slice with MC-n answers
      requirements.yaml             MR-* (mock-requirements/v0) with coverage
      02-mock-requirements.md       rendered from the YAML
      renders/                      screenshot per mock state
    target/
      dossier.md                    route, nav entry, placeholder, golden pages, onestack and SDK inventory  S5
  contracts/
    needs.yaml                      needs register, rule cards, state cards                S3, S5
    backend-readiness.md            P6 Appendix A; provisional (S3), final (S5)            S3, S5
  brainstorming/
    decision-policy.yaml            P3 9.6 product default, plus developer overrides       S4
    requirements.yaml               consolidated register: R-*, decisions, sign-offs       S4, S6-S7 (status)
    0003-consolidated-requirements.md   rendered from the register                         S4
  designs/
    0001-design-rollover-{page}.md          component map, routes, URL state, screen contract  S5
    0001-state-event-plan-{view}.yaml       P5 Appendix B, one per view                     S5
    0001-impl-rollover-{page}.md            phased impl tracker with Delivery Plan          S5
    0001-findings-rollover-{page}.md        build findings                                  S6
    0001-csharp-disposition-{page}.md       P11 ledger                                      S8
  qa/                               risk-model.md, test-plan.md, coverage-model.json, charters/, sessions/, findings.yaml, mutants.md, readiness.md, screenshots/  S6, S7
  verifications/0001-verification-rollover-{page}/
    index.md, 01-conventions.md (waiver ledger), 02-design-ux.md, 03-requirements.md, 04-behavior.md, 05-test-integrity.md, 06-qa.md  S6, S7
    (02, 04, 05 may be folded into index.md for a small page)
```

No scripts in the packet: helper scripts belong in the skill's `scripts/`, and a product script (a data generator) goes in Synapse's `scripts/` with the code it generates.

Durable test assets live in Synapse code, not the packet: `e2e/{feature}/{view}.plan.md`, `e2e/screens/{feature}.ts`, tests next to source (0002 Section 5.1).

**Reconciled with 0001 Section 8.1 and P3 Section 9.14.** Two deviations, both to keep the blind sides physically apart and to leave Stage 1 unchanged:

1. The legacy and mock source documents stay in `evidence/legacy/` and `evidence/mock/` (Stage 1 already writes there). 0001 and P3 put them in `brainstorming/0001-*` and `0002-*`; those numbers stay reserved and unused.
2. P3 keeps one `requirements.yaml` for all three documents. Here the consolidated register imports the two source files by path and commit, so a mock deriver never opens a file that holds `LR-*`.

`run/provisional.md` from 0001 is `run/decisions.md` (P3-OQ-15). The phase 1 known limit ("one folder per page") is resolved: the one folder is `evidence/legacy/` inside the packet. A P1 POC case may still write Stage 1 into its case folder.

## Packet hygiene

One `run/` per packet: decisions, checkpoints, and incidents of every stage go into the top-level `run/` files and timings into the top-level `run-log.md`, even when a stage runs in its own subagent or folder. A stage produced elsewhere (`stages[].produced_in`) has its stage-local copies merged when it is copied in.

**Never run Prettier over the packet.** `format:check` covers code and JSON only; one `prettier --write` on a run 02 packet rewrote YAML flow maps into block style (+2,475 lines in the legacy requirements) and had to be reverted.

**Clean-up after G7** (Stage 7 step 12), then commit locally:

| Delete | Why it can go | How to get it back |
| --- | --- | --- |
| `evidence/legacy/lens-runs/` (raw Lens output and any copied tools) | Regenerable; Stages 3 and 5 are done with it | `python <skill>\scripts\prepare_page.py --page <definition> --out <folder>` at the pins in `rollover-state.yaml` (Stage 8 does this for the disposition) |
| Superseded screenshots in `qa/screenshots/` | A later UI change replaced them (`v2-*`); keep still-valid states and say which show older styling | Re-capture; never in git ([below](#no-media-in-git)) |
| State and Event Plans for views that no longer exist | A decision removed the view | Git history; keep one plan for the page as built |
| `self-check.txt` files with 0 problems | Their result line is on the gate card | Re-run the validator |
| Stage-local `run-log.md`, `checkpoints.md`, `decisions.md`, `STATUS.md` | Merged into `run/` and `run-log.md` (check first; merge what is missing) | Git history |
| Any script in the packet | It belongs in the skill or in Synapse's `scripts/` | The skill |

Then remove the Stage 0 ESLint and Prettier ignores for the packet, run the CI list, fix links to deleted files (`rg` the packet for their paths), and record in `index.md` what was removed, why, and how to regenerate it. Rendered files whose sources stay (`01-legacy-requirements.md`, `02-mock-requirements.md`, `0003-consolidated-requirements.md`) and mock renders stay.

## No media in git

User rule (2026-11-24): screenshots and videos (`evidence/mock/renders/`, `qa/screenshots/`, Stage 1 `screenshots/`, Playwright videos) may live in the packet locally while working, but no image or video file is committed anywhere in the repo, at PR creation or on any push.

- **Stage 0 adds `<packet>/.gitignore`** with `*.png *.jpg *.jpeg *.gif *.webp *.bmp *.mp4 *.webm *.mov *.avi *.mkv`, one pattern per line, and commits it with the packet.
- **Before every commit and every push,** list media in the change: `git diff --cached --name-only` (commit) and `git diff --name-only origin/dev...HEAD` (push), each piped to `rg -i '\.(png|jpe?g|gif|webp|bmp|mp4|webm|mov|avi|mkv)$'`. Any hit, anywhere in the repo: unstage it (`git rm --cached`), or drop it from the unpushed commit, before going on.
- **In the PR,** copy the media to the agent store's `media/` folder and embed each one inline in the PR description as a GitHub user-attachment (`https://github.com/user-attachments/...`), not as a link to a file in the repo or the store. Packet documents name media by its packet path; it resolves only on the machine that captured it.

## `rollover-state.yaml`

```yaml
schema: rollover-state/v0
rollover: { page_id: 'FOR:1.2.2', slug: locations, name: 'Configure > Locations', views: [view-selected, view-all] }
legacy_kind: onestream                # onestream | websmith-dash (an xperiflow Dash page; Stage 1 "Websmith (Dash) page")
mode: check-ins                       # full-autonomy disabled while DRAFT
stop_points: [after-stage:all, after-milestone:all]
jira: null                            # XF-n once known
paths:
  packet: <abs path>
  synapse_worktree: <abs path>
  branches: { synapse: <name>, xperiflow: null }
pins:                                 # a change re-opens every stage approved on the old value
  synapse_base: origin/dev@<sha>
  solution: { repo: ais-for, commit: <sha>, dirty: false }
  frameworks: { repo: ais-frameworks, commit: <sha> }
  lens_store: <commit12>
  lens_store_used_by_stage1: <key>    # when Stage 1 was reused from another store; a difference re-checks the cited facts (stage 1)
  mock:                               # or: none
    design_system: onestack-v3        # aether-v2 only for a page no onestack export covers
    files: [{ file: <path>, sha256: <hash> }]
  xperiflow: <sha>                    # the spec Synapse is generated from
  spec_source: <sha>                  # SPEC_SOURCE.md; provisional or on xperiflow dev
target: { nav: MODEL_BUILD_NAV, section: configure, page: location, source: 'project-nav.ts:52', page_file: <path> }
                                      # or, for a route outside project-nav.ts: { route: <path>, approved_at_g0: '<user words>', page_file: <path or new> }
consent:                              # recorded for audit; never carried into a new session; one entry per live UI
  - { target: live_onestream, url: 'http://localhost:9000', read_only: true, at: <iso>, quote: '<user words>' }
  - { target: live_ui, url: 'http://localhost:5173', read_only: true, at: <iso>, quote: '<user words>' }
writes_approved: []                   # one entry per approved write plan: { action, target (env / app / project / build), at, quote, not_approved, cleanup }
delegation: null                      # { gates: [G4, ...], at, quote, asks_not_covered: [...] } when the user delegates
stages:
  - { id: 0, status: approved, started: <iso>, finished: <iso>, outputs: [scope.md] }
  - { id: 1, status: awaiting-gate }  # not-started | in-progress | awaiting-gate | approved | blocked | skipped | suspect
  - { id: 2, status: in-progress, produced_in: <path> }   # produced outside the packet; copied in after its gate
gates:
  - { id: G0, status: approved, by: '<as the user stated>', at: <iso>, quote: '<user words>', where: '<session or PR link>' }
asks_open: []                         # D-ids that pause requirements
blocked_on: []                        # { stage, reason, owner }
log:                                  # append-only, one line per event
  - '<iso> S0 gate G0 approved'
```

Rules: the agent writes `status`, `outputs`, and `log`; it writes a gate `approved` only with a quote of the user approving it in this session. **Parse the file after every write**: `python -c "import sys; sys.path.insert(0, sys.argv[2]); import yaml; yaml.safe_load(open(sys.argv[1], encoding='utf-8'))" rollover-state.yaml "$env:TEMP\pyyaml-rollover"` (or the `pyxperiflow` conda env's Python, which has PyYAML; the default `python` does not). In run 02 one edit merged two lines and the file stopped parsing until a later session noticed. `suspect` means an upstream pin or decision changed after approval (P3 9.11); the stage must be re-run or re-approved.

## Runtime budgets

From Locations run 01 (`run-log.md` in its packet; Stage 1 from the runtime profile). Budgets for a page of that size (one route, five backend calls); record actuals per step in the packet's `run-log.md`.

| Stage | Run 01 actual (min) | Where the time went |
| --- | ---: | --- |
| 1 | about 78 (target 30 with the scripts) | Lens queries and reading; see SKILL.md |
| 2 | about 72 over two sessions | 34 in the traversal, mostly browser workarounds; about 5 with [browser-capture.md](../browser-capture.md) |
| 3 | 11 | Route handlers, guards, geocoding; geodata |
| 4 | 4 | No skeptic pass ran (it is now required) |
| 5 | 3 | |
| 6 | about 45 | Build, QA subagent, local wiring, CI, review and fixes |
| 7 | about 29 | Live walk, mock states, report |

Stages 3 to 7 took about 86 minutes in one session, with about 95 shell calls. Shell calls cost 7 to 40 s each; batch them.

## Cross-stage guardrails

The full list is in `SKILL.md`. Per stage, each file repeats only what is specific to it. Decided 2026-10-13:

- **Routes** come from `src/features/forecast-project-layout/project-nav.ts` and the existing `page.tsx`; stages find them, never design them.
- **Mock** (updated 2026-10-14): prefer an onestack-themed export. For Forecast pages that is `SensibleAI Forecast v3 OneStack.dc.html` in the `SensibleAI Forecast Onestack Theme vCFH` folder (plus a standalone screen file when one covers the page); it supersedes the Aether v2 export, now a fallback ([stage 2](stage-2-mock-requirements.md#the-mock-source-updated-2026-10-14)).
- **UI standards:** tables, selected rows, filter popovers, toolbar icon buttons, and dead mock controls follow [../synapse-ui-standards.md](../synapse-ui-standards.md). Precedence: mock < standard < explicit user decision.
- **Shipped-UI screenshots** in the mock folder (`uploads/shipped-ui-screenshots/`) are legacy evidence: Stage 1 may read them by explicit path; Stage 2 never opens them.
- **Live OneStream** is allowed read-only once the user consents in the session; writes need one approval per named test project, and Stage 1 replays every action path with them ([live-replay.md](../live-replay.md#write-replay-stage-1)).
- **Shared surfaces with a known owner** (the xperiflow Dash job tracker) are entry points, never rolled over ([navigation-and-surfaces.md](../navigation-and-surfaces.md#known-shared-surfaces)).

## Sources

All under `synapse/docs/worklog/2026-10-08-dashboard-rollover-agent/brainstorming/`: `0001-dashboard-rollover-agent-workflow.md` (Sections 7, 8, 9, 10, 11, 12, P10 to P12), `0001-problem-solutions/p01-onestream-lens/` (Lens, nav map, shared surfaces, component and color mapper), `p02-websmith-reader/`, `p03-consolidated-requirements/`, `p04-mock-reader/`, `p05-target-design-mapping/`, `p06-backend-readiness/`, `p07-reliable-per-page-build/`, `p08-verification-strategy/`, `0002-autonomous-qa-system.md`, `0003-world-class-linters/`. Synapse rules: `AGENTS.md`, `.cursor/rules/*.md`, `.cursor/skills/code-review*/`, `docs/guides/feature-architecture.md`, `.github/pull_request_template.md`. xperiflow rules: `onestream-python/.claude/skills/py-design-package-architecture/` (the 7-layer rule; xperiflow has no copy) and `xperiflow/.claude/skills/xpf-new-fastapi-endpoint/SKILL.md`.
