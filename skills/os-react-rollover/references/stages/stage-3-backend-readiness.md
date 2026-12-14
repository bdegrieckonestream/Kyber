# Stage 3: Backend readiness (provisional pass)

**0001:** the contract index in Stage 1, P6 pass 1 ("provisional plan at Stage 1, so the developer is warned early"), P2 coverage for embedded Websmith content. **Readiness:** draft-able with known gaps (Contract Index, Route Guard Index, Consumer Index, and the P2 Coverage Engine are not built; all by hand).

## Purpose

Before reconciliation decides anything, know for every backend need whether a browser can reach it through `/api/xperiflow/*`, whether it means the same thing, whether the server enforces the rules that protect it, whether a rejection says why, and whether it is tested. Find what is missing, what OneStream owns, and where each piece of legacy logic should live. Stage 4 needs these verdicts to route "new in mock, no backend" and placement questions.

## Inputs

- `evidence/legacy/requirements.yaml`: `coverage.backend_operations` (BO-n), LRs of kind `causes` and `enforces`, `unknowns`; `00-page.md` Layers; `lens-runs/` (handler chains, `xperiflow_call`, `job_post`, `onestream_db`, `dm_sequence` effects).
- `evidence/mock/requirements.yaml`: MRs that read or change data.
- Synapse: `src/lib/xperiflow/openapi/xperiflow.yaml`, `src/lib/xperiflow/generated/`, `SPEC_SOURCE.md`, the proxy `src/app/api/xperiflow/[...slug]/route.ts`.
- XBR generated clients (C# method to route template), xperiflow route modules and guard helpers, Websmith model and controller files for embedded content.

This stage reads both sides, after both are frozen. It writes nothing back into Stage 1 or Stage 2 outputs.

**`readiness.md` is not evidence.** Its per-page entries (for example "likely rule gap") were written before any stage ran; treat each as unverified until this stage reads the route handler. Locations' readiness expected the delete-with-mapped-targets rule to need xperiflow work; the server already enforces it (409, `location_resource.py:146-150`). Decisions likewise come from the packet (`rollover-state.yaml`, `run/decisions.md`), never from readiness defaults.

## Procedure

1. **Collect needs** (P6 9.2 normal form) into `contracts/needs.yaml`: one per backend operation, per guard, per piece of OneStream-owned state, and per mock behavior that implies data. `kind`: query, command, rule, state, policy, preference. `origin`: lens, websmith, mock, p5. `serves`: LR and MR ids.
   - **Client-only needs.** Data the page bundles rather than fetches (map shapes, a country list, icons, fonts) is a `preference` need with `client_only: true`, its source, version, and **licence**. Check the licence before the data is generated or committed, and record it in `run/decisions.md`; data under a licence that Synapse cannot ship (LGPL data files, a keyed tile service) is a G4 card. Locations run 01 found an LGPL country list in `src/` only after the build (D-58).
2. **Map each need to the contract.** C# client method, then its route template in the XBR client, then the `operationId` in Synapse's `xperiflow.yaml`, then the generated SDK function. Record each hop with file and line. A route with no `operationId` in the Synapse spec is `missing-endpoint` (or `proxy-domain-missing` if the path is not under a canonical proxy domain). For `legacy_kind: websmith-dash` there is no C# client or XBR hop: the Dash page calls xperiflow services in-process, so step 6 is the main mapping and `needs.yaml` records `xbr: none` on each need.
   - **Resource scope.** Record the path parameters that scope each operation (for example `projects/{project_id}` or `buildinfos/{buildinfo_id}`), and compare them with the ids in the Synapse route. A requirement that assumes another scope (a list "per build" when the route is project-scoped) is a requirement change: an ask for Stage 4, not a note. Locations' CL-LOC-10 assumed build scope; the routes are project-scoped (D-24, D-31).
   - **Request fields.** For each command, list each request-body field with its accepted values (type; free text or a fixed set; required or optional; length) and what the server does with it (for example, geocoding an address into a formatted address and coordinates), plus the database constraints behind it (unique, not null). Cite the body model and the handler.
   - **Narrowed fields.** If a G2 answer (`MC-n`) or an MR narrows a field the backend accepts (a list where the body takes free text, required where it is optional, a shorter range), that clarification is re-opened. Record a contradiction in `needs.yaml`, mark the MR and the MC answer Suspect, and hand it to Stage 4 as an ask that changes a requirement. Report the narrowing itself, not only its side effects (Locations run 01 reported "one Location per country" as a side effect of a country-only Address, and moved on).
3. **Grade the five checks** (P6 9.3): RC1 reachable, RC2 correct (every facet the page uses has the same semantics), RC3 enforced, RC4 explained (reason code in the spec), RC5 proven (provider and consumer tests tagged with the need id). Verdicts: Met, Met with workaround, Partial, Missing, Client-only, Decision, Unknown.
4. **Rules** (P6 9.4). From LR `enforces` items and guards that run before a backend call, and from mock disabled states as evidence only. For each rule: the bypass test, class `integrity` | `affordance` | `decision`, legacy enforcers, and the target enforcer found by reading the xperiflow route handler (`validate_resource_buildstate`, offline checks, access checks). **Read the handler and its service before proposing an L2 lane**: the rule may already be enforced. An integrity rule with no server enforcer on the route the page will call is `rule-not-enforced`. When legacy paths disagree, default to the stricter rule and raise a card.
5. **OneStream-owned state** (P6 9.6): OneStream concept, then proxy (tier 4 behind a named tier-3 route); edit buffer filled then sent to an Xperiflow write, then relocate to React draft and drop the table; Forecast-only persistent state, then relocate to Xperiflow; read outside the workspace, then proxy and Keep as DataFlow; nobody reads it, then drop. One state card each.
6. **Websmith content** (P2, by hand): list the Dash model's service calls for each embedded-web LR, or for every backend operation of a `websmith-dash` page, and find the REST route that reproduces each service call (same service, same filters and shaping); Missing or Partial gets a gap reason and a proposed route and DTO.
7. **Placement** (0001 P6 rubric plus P6 9.7): the lowest tier that can own the logic correctly: React, Synapse server (composition only, no business rules, never a DataFlow or OneStream call), Xperiflow, DataFlow behind Xperiflow. No home: a true spike, an ask for G4.
8. **Consumer risk** (P6 9.9): for any proposed route change, the C# client method, its FOR callers, Dash and MCP callers. Additive changes need no card; a tightened guard or changed meaning needs a G4 card; a changed meaning gets a new route.
9. **Write** `contracts/backend-readiness.md` from P6 Appendix A with `Status: provisional (LR and MR set)` and the evidence commits. Each Missing or Partial need names its target service, repository, and entrypoint ([below](#missing-endpoint-handling)). List the Gate 1 cards for G4, and hand Stage 4 the list of MR needs that are Missing or Partial and every re-opened clarification.

## Missing-endpoint handling

A Missing or Partial need becomes a card with options: build it additively in xperiflow (lane L2, following `xpf-new-fastapi-endpoint` and the [7-layer rule](stage-6-build.md#xperiflow-7-layer-rule)), defer with a ticket, or drop the requirement. The L2 option names where each piece will live: the service it extends (or, only when no service owns the data, the new service on the manager pattern), the repository and unit of work that read the data, the entrypoint function and `Depends` provider that wire it, and the resource that exposes it. Find the owning service by reading `xperiflow/source/managers/` and the route's existing dependencies, not by copying a neighbouring resource. Never: call xperiflow from the browser through raw `BACKEND_URL`, put business rules in Synapse server code, call DataFlow or OneStream from Synapse, change what an existing route means, or write code in this stage.

## Outputs

`contracts/needs.yaml`, `contracts/backend-readiness.md` (provisional).

## Gate

None of its own. Its cards (rule classes marked Decision, proxy or relocate, consumer risk, waivers of RC4 and RC5, true spikes, client-only licences) are decided at G4. RC3 cannot be waived for an integrity rule: enforce it or drop the requirement.

**Check-in after Stage 3.** With `stop_points: after-stage:all`, the run stops here too. Show the gate card shape with "Stage 3 check-in" as its name: every Missing and Partial need with its G4 options (build in xperiflow as lane L2, defer with a ticket, drop the requirement) and the agent's recommendation, so a large decision such as a new xperiflow lane is seen before Stage 4 starts. The user may answer a card early; the answer is quoted into `run/decisions.md` and G4 still lists it. "Continue" starts Stage 4 and decides nothing.

**When the user decides otherwise.** If the user chooses a client-side guard for a rule this stage graded `integrity` (Locations: the Pipeline lock as a read-only UI, A-14), reclassify the rule `class: decision` with the user's quoted words, and add a Loss Register follow-up for the server guard (lane L2, ticket needed). The agent never picks between the rule and the user.

## Tools

`rg` in the shell over xperiflow, XBR, and the Synapse spec; `sai lens trace` and `find`; `xpf-dataflow-csharp-python-workflow` skill only to understand an existing DataFlow lane.

## Guardrails

- Read-only on every repo. No-regret drafts (P2 3.7) wait for G5 and Stage 6.
- No live OneStream calls to confirm behavior without consent.

## Gaps logged

- **Indexes not built.** P6 spikes S1 (Route Guard Index), S2 (`GuardBeforeCall` facts), S5 (Consumer Index) are not started; this stage reads files by hand and says so in the plan header.
- **No reason codes yet.** Xperiflow's error envelope has no `reason` field (P6 9.5, P6-OQ-1). RC4 fails everywhere until an xperiflow change adds it; recommend waiving RC4 per need at G4 unless the page must branch on the rejection.
- **Pass 1 scope.** P6 runs pass 1 on the LR set alone; here it also covers MR needs, because P3's `new-in-mock-no-backend` route needs a backend verdict before G4.
