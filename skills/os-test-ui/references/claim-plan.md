# Claim plan (`plan.json`) and verdicts

The plan is written before the browser opens and frozen with `verify_run.py freeze`. From then on the auditor checks every result against it. Source: brainstorm PV1 (claims), PV5 (oracles and controls), PV8 (frozen plan, quotes, verdict ceilings).

## Format

```json
{
  "pr": { "repo": "DataSenseSoftware/synapse", "number": 107, "head": "<head sha>", "base": "<merge-base sha>" },
  "application": "<application name>",
  "claims": [
    {
      "id": "C1",
      "kind": "feature",
      "statement": "The Overview plots one line per selected forecast version",
      "source": { "file": "sources/pr-body.md", "quote": "confirm one line per version" },
      "route": "/<application>/forecast/analytics?project_id=7&buildinfo_id=1",
      "state": { "backend": "live", "project": 7, "build": 1, "access": "read", "why": "only project with versions and a hierarchy" },
      "steps": ["Open the Overview", "Wait for the chart"],
      "expected": ["The legend lists 'PennyBlack... ~ Forecast #1'"],
      "control": { "type": "base-build", "why": "the base build has no timeline, so the legend is absent" }
    }
  ],
  "coverage": {
    "Timeline legend": ["C1 one entry per version", "C16 three versions (mock)", "C20 click hides and shows a line"],
    "Too-fine granularity error": ["gap: the selector only offers native or coarser tiers"]
  },
  "not_covered": ["Dash iframes", "applications other than the one under test"]
}
```

`coverage` is required: `freeze` refuses a plan without it, with a feature that lists no case, or with a claim that no feature lists. See [coverage-matrix.md](coverage-matrix.md).

| Field | Rule |
| --- | --- |
| `id` | `C1`, `C2`, ... The spec's test title starts with `C1:` |
| `kind` | `feature`, `bug`, `visual`, `regression`, or `refactor`. Per claim, not per PR: one PR can fix a bug and add a feature |
| `source.quote` | Copied **verbatim** from a file in `sources/` (whitespace and case are normalized). It is what makes the expected result right. The code is never a source |
| `source.inferred` | `true` when nothing in `sources/` says what is right (thin tickets are normal). The claim tops out at Needs human; put the reason in `statement` | <!-- pragma: allowlist secret -->
| `route` | The URL path the spec opens, with the application segment and query |
| `state.backend` | `live` (local engine, real data) or `impossible` (add `why`: what the engine cannot do; the claim is reported Blocked and has no spec). `mock` is rejected at freeze. `access` is `read` or `write`; a `write` on `live` needs the user's approval first |
| `expected` | One entry per `expect:` step in the spec, worded the same |
| `control.type` | `base-build`: the same spec must fail on the base build **at an `expect:` step**. `none`: give `reason`; the claim tops out at Needs human |

## Which claims to write

- **From the coverage matrix.** Every case in `coverage` ([coverage-matrix.md](coverage-matrix.md)) is a claim: each toggle state, each tooltip, each selector option, each cardinality. The description decides what is *right*; the diff decides what gets *tested*. A case nobody wrote down a rule for is still a claim, with `"inferred": true` and a screenshot: Needs human is coverage, a missing case is not. <!-- pragma: allowlist secret -->
- **From the PR's own test plan.** "Browser check still to do: ..." lines are claims the author did not get to.
- **Bug fix:** red then green. The spec reproduces the bug's symptom in an `expect:` step; it must fail on base and pass on the PR. If base does not show the bug, the claim ends Unproven with that reason. Do not stop to ask (decided 2026-10-14).
- **Feature:** one claim per acceptance criterion or test-plan line. The base build is the control: the feature is absent there.
- **Fit and finish (`visual`):** before (base) and after (PR) screenshots of the same state and viewport. Always Needs human.
- **Regression:** one claim per directly changed screen: the screen loads its data, the guards stay clean, and the controls the PR did not mean to change still work. Its control is usually `none` ("checks that nothing broke; base also passes") unless the claim names something base gets wrong.
- **Affected screens:** a changed `src/app/**/page.tsx` or `layout.tsx` is its route (a layout covers every page under it). A changed `src/features/<f>/**` file reaches the pages that import it: `rg -l "features/<f>" src/app`. Shared code (`src/components`, `src/lib`) reaches many screens; smoke the main ones and list the rest in `not_covered`.

## Verdicts

The auditor starts every claim at Pass and only lowers it. Each reason is printed in the report.

| Verdict | When |
| --- | --- |
| **pass** | 3 of 3 PR replays passed, the base control failed at an `expect:` step, the quote is in its source, the plan and allowlist were frozen before the first attempt, and the start and end fingerprints match |
| **needs-human** | Visual claim; inferred expected result; quote not found; control `none` |
| **unproven** | Fewer than 3 replays; base also passed (the check cannot tell the builds apart); base failed somewhere other than an `expect:` step; base control not run |
| **flaky** | Some PR replays passed and some failed |
| **fail** | Every PR replay failed at an `expect:` step, or a guard tripped (console error, page error, proxy 5xx) |
| **blocked** | Every PR replay failed outside an `expect:` step (navigation, login, a locator timeout before the claim's step): the claim was never checked |
| **not-run** | No attempt on the PR build |
| **unverified** | The plan or allowlist changed after freeze, a worktree or backend container changed during the run, a worktree had uncommitted changes, or a live spec forced state |
