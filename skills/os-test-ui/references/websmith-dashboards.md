# Websmith (Dash) dashboards (draft)

**Draft, one live try.** The main procedure in [SKILL.md](../SKILL.md) is Synapse-only. This file records what the design work found for the second surface: Websmith dashboards, which are Dash pages served by xperiflow and recorded from their own URL. Nothing here is automated by the skill yet (`stack.ps1`, the plan format, and the auditor know only Synapse); a Dash run is the same ideas done by hand with clips.

Source of truth: the Synapse worklog design, branch `bdegrieck/playwright-verification-brainstorm`, `docs/worklog/2026-10-13-playwright-pr-verification/brainstorming/0001-playwright-pr-verification/0001-playwright-pr-verification-for-synapse.md`, **Section 15** ("Websmith (Dash) dashboards"). Read it from the branch (the worktree is at `C:\dev\repos\ai-xperiflow\synapse-worktrees\bdegrieck\playwright-verification-brainstorm`; paths there are over 260 characters, so use the `\\?\` prefix in PowerShell). Do not copy its map here: it will change, and the map is meant to be regenerated from xperiflow's `register_page` calls (PV-OQ-16). This file is a pointer plus the facts a run needs first.

## Where the map is

- **15.1**: the map of every dashboard page: module, endpoint path, required path params, query params, where each value comes from, and a verified/unverified status. 34 page modules counted on xperiflow `dev` at `d16f359835` (2026-10-15).
- **15.2**: how a verifier fills the params for a project and build (never from memory).
- **15.3 to 15.4**: recording from the direct URL, and the claim record's `surface`, `page`, `params`.
- **15.5**: claims derived from xperiflow PR 7001. **15.7**: the live probe result.

## The one verified entry

Forecast Analysis. The URL is `{dashBase}/dash{path}?app_name={application}&...`, with `dashBase` `http://localhost:11177` on the local stack: <!-- pragma: allowlist secret -->

```
{dashBase}/dash/forecast-analysis/projects/<project_id>/buildinfo/<buildinfo_id>?app_name=FOR&prediction_call_ids=[1]
```

| Value | Meaning |
| --- | --- |
| `project_id` | Framework `Project.ID` |
| `buildinfo_id` | The project database's `BuildInfo.ID` (the online build) |
| `app_name` | The OneStream application, for example `FOR` |
| `view_type` | `all`, `timeline-chart`, `metrics`, `growth-rates` |
| `prediction_call_ids` | **JSON array** of project-DB `PredictionCall.ID`. Without it the page loads with no version ticked and shows "No analytics are available for the current chart configuration" |
| `analysis_granularity` | `D`, `W`, `M`, `Q`, `Y` (default: the project's native frequency) |

List and object params are JSON strings in the query. That is the opposite of Synapse's no-JSON-in-the-query rule, so build Dash URLs by hand and never with Synapse's URL helpers. The local stack needs no sign-in for a direct Dash URL (verified: HTTP 200 with no cookies). Every other row in Section 15.1 is "path verified" at best: rendering it is unproven.

## Recording notes (from the PR 7001 try)

- Wait for **content**, not the plot container: `.js-plotly-plot` exists while the chart is empty. The recorder waited for the legend text "Actuals". Whether Dash exposes a loading attribute is unknown.
- Page load and first render take 7 to 10 s; trim each clip to start one second before the page is ready. Dash controls change content without changing the URL, so a spec asserts content, not location.
- A claim's evidence may be in a different view than the default (the Actuals line color shows only in the Weekly chart); name the view in the claim.
- Reviewers cannot open `localhost`: report the page key and params (`forecast-analysis, project 7, build 1, granularity W`), not a link.

## The xperiflow PR verification caveat

A Dash page change is an **xperiflow** PR, and its base often cannot run on the local Docker stack, which is a `dev`-based image. PR 7001's base was `hotfix/v4.4.1`, about 2,170 files behind `dev`: a bind mount of the hotfix tree never became healthy (SQL "No credentials were supplied"; Python also spent 7+ minutes importing over the Windows bind mount). What worked:

- **Base = the running image.** **PR = the image plus the PR's own diff**: `git diff <merge-base> <head>` for the changed source files applied cleanly to the image's copies, `docker cp`'d into a created container on the `appnet` network with the same environment as `xperiflow-dash` (port 18002; healthy 96 s after start).
- So the comparison is "the image" against "the image plus this PR's diff", not "the PR's base" against "the PR's head". The report must say so. If the diff does not apply to the image's files, the run is `not-run: environment`, with that reason.
- Creating a container and `docker cp` touch Docker. This skill's guardrails (no Docker or dev-server changes without approval) apply: ask first.

## Tried once

Xperiflow PR 7001 (XF-18889 neutral timeline colors; XF-19426 Analysis Granularity floor), 2026-10-15, local Docker, real data, no mocks. Six clips (C1 colors, C2 daily dropdown, C3 Weekly redraw, on both builds) were posted as a comment, https://github.com/DataSenseSoftware/xperiflow/pull/7001#issuecomment-6197031928. The bug-fix claims (floor, URL fallback, no error box) could not be shown red then green: all nine local projects are daily, so there is no weekly or monthly project (PV-OQ-20). Side finding: a Dash "Dependency Cycle Found" console error on both builds.
