# Stage 6: Build

**0001:** Stage 7 (execute, M1 to M4), Stage 7b (QA authoring); P6 9.9 lanes; P7 Sections 8.2 to 8.9; P8 Section 8.4 (tags), 8.6 (Test Integrity Guard); 0002 Sections 9 and 10. **Readiness:** draft-able with known gaps (Synapse rules, review skills, CI, and SDK pipeline exist; no `npm run verify`, rule registry, arbiter, or canary corpus; no hermetic Playwright or MSW, so QA authoring is limited).

## Purpose

Implement the approved plan on the rollover branch, so that every phase ends with the CI checks green and zero open review findings (or recorded waivers), while an isolated QA author writes acceptance tests from the spec, not from the code.

## Inputs

- `designs/0001-impl-rollover-{page}.md` (approved at G5), the design doc with its screen contract, the State and Event Plans, `contracts/backend-readiness.md` (final), `brainstorming/requirements.yaml`.
- The Synapse worktree on the rollover branch; for an L2 lane, an xperiflow worktree on a new branch off xperiflow `dev`.

## Procedure

1. **Preflight.** In the Synapse worktree: confirm the branch and that its base is the pinned `origin/dev`; copy `.npmrc` and `npm ci` ([local-run.md](../local-run.md#synapse-from-the-rollover-worktree)); run the CI list (below) once, with the build variables on the build line only, and record the baseline result. A red baseline is reported, not fixed silently; first check that no build variable leaked into the other checks.
2. **M1 Backend lanes** (only if the plan has them):
   - **L2 xperiflow:** follow `xpf-new-fastapi-endpoint`; additive changes only (new route, optional parameter, field, or reason code); guards and reasons in the service; provider tests tagged with need ids; regenerate `xperiflow.yaml`. **Every xperiflow change follows the [7-layer rule](#xperiflow-7-layer-rule).**
   - **L3 provisional contract, local:** in the Synapse worktree, `npm run sync:spec` (reads `../xperiflow/xperiflow/source/service/openapi/xperiflow.yaml`, so the xperiflow checkout must be that sibling, or copy the spec by hand), then `npm run gen:sdk`. Record `pins.spec_source: provisional xperiflow@<sha>` in `rollover-state.yaml`. The GitHub `spec-sync.yml` dispatch is a G8 action.
   - **L1 DataFlow:** exception stop; hand to the user (it needs `ods item push`).
3. **M2 Data layer:** fetchers over the generated SDK through `/api/xperiflow/*`; Zod parse at the boundary, the message rendered by the component; query keys under the project key hierarchy; named write-key functions per E5 (P5 9.4); mutations; gate functions mirroring server rules and switching on `reason` where one exists; key-scoped drafts.
4. **M3 UI composition:** replace `PagePlaceholder` in the page's existing `page.tsx` (the route from `project-nav.ts`) with the feature component; for a new route approved at G0, the placeholder entry committed at M2 (step 6); do not add, move, or rename routes or nav entries, and do not rebuild chrome the project shell already draws (sidebar, top bar, build statistics footer). Legacy views become in-page state as the State and Event Plan says. Feature components from `@onestack/ui`, icons from `@tabler/icons-react`, tokens from `@onestack/theme`; tables, toolbar actions, and selection as [../synapse-ui-standards.md](../synapse-ui-standards.md) says; every state the plan lists (loading, empty, error, locked or read-only, permission-denied); URL writes with `router.replace`; no `useEffect` outside P5 9.8, each with a one-line comment naming the external system. A shared surface stays an entry point with its `boundary`; an interim Dash iframe is built only from `dashBaseUrl` and only if G4 or G5 recorded it as a development-only Defer (OQ-6).
5. **M4 Developer tests:** unit tests for every gate, URL-state parser, view-model mapper, and draft reducer; integration tests for fetchers and mutations (success, at least one error, the request shape) and for each view state, at the level the repo supports today. Tag each test with the `R-*` ids it verifies (Vitest `tags`; check the installed version supports it, else put the id in the title). **The v0 integration level is a mocked generated SDK module**, because jsdom rejects the SDK's relative `Request` ([local-run.md](../local-run.md#tests-mock-the-generated-sdk-module)); do not mock the feature's own data modules where the SDK mock serves.
6. **QA design and authoring (0001 5b and 7b)** in one fresh subagent that never reads `src/features/<feature>/`. Its inputs are the register, the screen contract (including its public entry for tests), the State and Event Plans, and P8 8.4's minimum evidence per kind. It writes the risk model (`qa/risk-model.md`, and `risk` on each `R-*`), the test plan (`qa/test-plan.md`, or `e2e/{feature}/{view}.plan.md` once Playwright exists: `R-*` ids, rung, levels, oracles), and acceptance tests that fail against the placeholder page first. Any `R-*` that rests on a delegated decision, or came from a `contradiction`, is at least `med` risk, and its test checks the accepted values legacy had. Launch it once the screen contract is fixed, in the background beside M2 and M3, and before M3 lands. **A new route has no placeholder:** commit a placeholder feature entry (for example `AiServicesLogPage` rendering only its heading) with its `page.tsx` at M2, run the QA author's tests against it, and record the red run in `qa/test-plan.md`. In run 03 the route was new (D-9) and the author started after M3, so its 77 tests passed on the first run and never showed a red. Without hermetic Playwright and MSW, the acceptance tests are Vitest component tests over the SDK mock; Playwright suites stay `not-run` for Stage 7.
   - **Contract changes.** When a Stage 6 decision changes a value the screen contract or the register quotes (a filter value, a count of calls on load, a role), update the contract in the same commit as the decision and tell the QA author. Run 03's author found two such defects (D-49's root task filter, and a call count that included the on-expand call).
7. **Convention loop, every phase** (P7 8.5):
   1. Scoped checks until green ([while iterating](#while-iterating-scoped-tests)), then the CI list once for the round.
   2. Judgment review in a **fresh subagent** using `.cursor/skills/code-review/SKILL.md` on `git diff origin/dev...HEAD -- . ':(exclude)docs/worklog' ':(exclude)src/lib/xperiflow/generated'` (the packet is not code, and `check:sdk` covers the generated SDK; run 03's final review); findings must quote a line in the diff and name a rule. An L2 lane gets its own fresh review subagent on the xperiflow diff (`git diff origin/dev...HEAD` in the xperiflow worktree), which audits every changed file against the [7-layer rule](#xperiflow-7-layer-rule) and `py-design-package-architecture`: what each new piece does and which layer it is in, imports a layer may not make, an engine or SQL outside a repository, a service built by hand instead of through an entrypoint and `Depends()`.
   3. Fix with `.cursor/skills/code-review-fix/SKILL.md` (smallest change; verify each fix with the scoped tests, not the full suite).
   4. A finding the builder disputes goes to the user (no arbiter yet); a dismissal is a waiver with kind and reason in `verifications/.../01-conventions.md`. So does a fix that changes another feature's code (extracting a shared hook both use: run 03 R3-M1, 'extract').
   5. Budget: three local rounds, then an exception stop listing every open finding.
8. **Commit locally** after each green phase, with the Jira key when there is one. Stage files by explicit path for each milestone; never commit `.env`, `.env.local`, or the local mapping edit. Move files with a plain move, or `git mv` followed by `git restore --staged <old> <new>`: `git mv` stages the rename at once, and in run 03 it landed in the data-layer commit instead of the one that changed its callers. `lint-staged` takes about a minute per commit. No push, no PR, no workflow dispatch.
9. **Checkpoints (G6):** at each stop-after mark, show the gate card with what was built, the CI list and review results, and screenshots of each touched state from the local dev server next to the mock render for that state. Run the page as [local-run.md](../local-run.md) says (worktree `.env`, `npx next dev -p <port>`, which engine is on 11177). Use real data only, never a fake xperiflow backend: a state real data cannot reach without a write follows the [real-data rule in Stage 7](stage-7-verify-and-qa.md#live-verification-uses-real-data). Capture as [browser-capture.md](../browser-capture.md) says.

**The CI list** (what `ci.yml` runs, in order; use `npm run verify` instead once it exists). Only `npm run build` gets the four build variables, as in `ci.yml`; the other checks run with no extra environment, because four `src/lib` tests read those variables and fail when they are set (run 03's baseline looked red on a clean `dev`):

```bash
npm run lint && npm run format:check && npm run typecheck && npm run check:sdk && npm test
AUTH_SECRET=ci-build-secret USE_DEV_AUTH=true NEXTAUTH_URL=http://localhost:3000/api/auth BACKEND_URL=https://build.invalid npm run build
```

In Windows PowerShell 5.1, which has no `&&`, run them one at a time and stop at the first non-zero `$LASTEXITCODE`. Set the build variables in a child process (`powershell -NoProfile -Command { $env:AUTH_SECRET='ci-build-secret'; $env:USE_DEV_AUTH='true'; $env:NEXTAUTH_URL='http://localhost:3000/api/auth'; $env:BACKEND_URL='https://build.invalid'; npm run build }`) so they do not stay in the session for the next check.

**When to run it.** The full CI list runs at most once per review round, and always once before G8 (Stage 7's V1 run on a clean checkout counts). The preflight baseline is the other full run.

### While iterating: scoped tests

After each change, run only the tests the change can affect, with `npx vitest run <paths>`:

- the feature folder (`src/features/<feature>/`);
- any shared module the change touched (for example `src/hooks/` or `src/components/`);
- the tests of every feature that imports that shared module, found with `rg` on its import path (`rg -l -F -e '@/components/<module>' src`).

Add `npx tsc --noEmit` or `npm run lint` when the change could break them. Never narrow the scope by skipping or deleting a test the change affects. In run 03 one full `npm test` took several minutes, it was repeated after every small fix, and under that load one acceptance test timed out once and passed alone.

### xperiflow: 7-layer rule

Before writing any xperiflow code, read `py-design-package-architecture` (`c:\dev\repos\ai-shared\onestream-python\.claude\skills\py-design-package-architecture\SKILL.md`, with its `reference-layer-dependencies.md` and `reference-di-entrypoints.md`) and `xpf-new-fastapi-endpoint`. The xperiflow repo has no copy of the rule. Layers, outermost first: Entrypoints, Protocol Surface (`rest/`), Services, Frameworks, Adapters, Domain, Configs. Put each piece of logic in its layer:

- **Resource** (`rest/`): parses the request, calls services injected with `Depends()`, and maps the result to the response. It imports only entrypoints (to create services) and domain (for types). No engine, SQL, pandas shaping, or arithmetic here.
- **Service:** the business logic, as an orchestration facade that never hardcodes its dependencies.
- **Adapters:** database access through a repository and a unit of work.
- **Entrypoint:** the wiring, a `create_<x>_service(si)` function (and a test entrypoint), plus a `Depends` provider under `service/fastapi/dependencies/`.

Extend the service that already owns the data. Add a new one only when none does, and then follow the existing manager pattern (`xperiflow/source/managers/job/` and `task/`: an `I<X>Repository` with a SQLAlchemy repository, a unit of work, the entrypoints, the provider). A neighbouring resource is not precedent: `system/v1/logging/telemetry` queries the database in the resource. In run 03, M1 added `GET /conduit/v1/jobs/activity-summary` with its own engine, a raw-SQL call, a pandas helper, and capacity arithmetic all in the resource; the user caught it after the fact ("Any xperiflow change should follow the 7 layer architecutre rule"), and the fix (`370cdbb365`) moved it into a `TelemetryService` under `managers/telemetry/` and capacity into `EnvironmentContext.task_capacity()`, with the HTTP contract unchanged.

## Outputs

Code and tests on the rollover branch (local commits); `designs/0001-findings-rollover-{page}.md`; `verifications/0001-verification-rollover-{page}/01-conventions.md` (waiver ledger); `e2e/screens/{feature}.ts` and the plan file if Playwright exists; `rollover-state.yaml` pins; `R-*` status `Implemented` once merged into the branch with its code.

## Gate G6

One stop per stop-after mark (default: after each milestone). Answer: continue, fix with notes, or stop.

## Tools

`xpf-new-fastapi-endpoint` and `py-design-package-architecture` (onestream-python) for an L2 lane; Synapse `code-review` and `code-review-fix`; `core-al-autonomous-orchestrator` only with the Delivery Plan set to local commits and no PRs; the Cursor IDE browser on local Synapse for checkpoint screenshots; `scripts/cdp_png.py`.

**Time (run 01):** about 45 minutes, half of Stages 3 to 7: the build about 8, developer and QA tests about 9 (the QA subagent ran in parallel), local wiring and an engine restart about 5, the CI baseline, CI list, and commits about 9, review and fixes about 10 (`run-log.md` in the Locations packet).

## Guardrails

- Follow `.cursor/rules/*.md` and `AGENTS.md`. Ban list worth repeating: no `any`, non-null `!`, or unjustified `as`; `??` over `||` except for strings; explicit return types outside components; named exports outside `src/app`; `@/` imports; no `lucide-react` or `@radix-ui/*`.
- Never delete, skip, or weaken a test to get green; a change to an assertion needs a reason the user approves (P8 8.6).
- Never change the meaning of an existing xperiflow route; never add a Synapse server route that holds business rules.
- Every xperiflow change follows the [7-layer rule](#xperiflow-7-layer-rule): the resource parses, calls injected services, and maps; logic in a service; database access through a repository and unit of work; wiring in an entrypoint and a `Depends` provider. Copying a neighbouring resource does not show compliance.
- No live OneStream in this stage, except read-only lookups the user has consented to in this session (for example, checking a label or a state while building); no writes.
- A route change, or an edit to `project-nav.ts`, is out of scope unless the user asks for it.

## Gaps logged

- **No `npm run verify`** (P7 item 1). The CI list above is the substitute; `check:sdk` regenerates the SDK, so run it after any spec change.
- **No arbiter, canaries, or rule registry** (P7 items 5 to 8). Disputes go to the user; reviewer recall is unmeasured.
- **No hermetic e2e** (testing-strategy branch not landed). Integration tests for `causes` and `handles` run over the mocked SDK module; every Playwright-based QA deliverable is `not-run`.
- **`AGENTS.md` lists no `format:check`**, but CI runs it; the CI list above includes it.
- **Table library.** `@tanstack/react-table` is the standard but not yet a Synapse dependency on `dev` (the Assign branches add it); adding it needs G5 approval and an ownership note (DC-5). `ColumnFilterPopover` is on the same branches only ([standards](../synapse-ui-standards.md#tables-interim-until-onestack-ships-table-styling)).
