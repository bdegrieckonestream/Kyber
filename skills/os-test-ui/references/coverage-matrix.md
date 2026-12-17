# Coverage matrix: every feature and interaction the diff adds

The PR description says what the author meant to test. The diff says what a user can now do. Test **every** thing the diff adds, not only what the description mentions. A reviewer who reads "4 pass" has to be able to see which features those four touched and which they did not.

Write the matrix in step 5, before the claims, and put it in `plan.json` as `coverage`. `verify_run.py freeze` refuses a plan without it, or with a claim that no feature lists. The report prints it as a table with each case's result, so a gap is visible.

## Build it from the diff

Read every changed component and hook under the screen's feature folder (`src/features/<f>/components/**`, `hooks/**`). List each of these as a row:

| Diff adds | Cases to write | Screenshot |
| --- | --- | --- |
| A toggle, switch, or checkbox | **Both states**, plus off, then on, then off again. Show what each state changes on screen, not just that the control is enabled. Check the request it sends, or that it sends none when the answer is cached | Each state, with the result visible |
| A tooltip, hover card, popover, or `title` | **Each one** the diff adds: help icons, chart hover cards, truncation titles. For a chart hover card, hover each kind of point (a forecast date, an actuals-only date) and each layout the code has (one column, two columns past N rows). A native `title` cannot be screenshotted: assert the attribute | The tooltip open |
| A selector (combobox, radio, tabs) the new UI reacts to | **Every option**, one case each. Check the URL, the request body, and the visible wording for that option (axis, caption, hover dates) | One per option |
| A list or series drawn from data | **Data cardinality**: zero, one, several of each axis the UI multiplies by (versions per project, challenger projects, rows past a layout threshold), plus a failing item | One per variant |
| A legend or list item that can be clicked | Click it, then click it again; check the visible effect both times | Both states |
| A request the screen sends | Count and bodies for each state above. A count that disagrees with the PR body is a claim failure, not an observation | — |
| Anything with a threshold in code (`MAX_ROWS = 8`, `> 500 points`) | One case under and one over the threshold | Over |

A case that needs data the engine does not have is **not** "not covered": seed the state on the engine (SKILL.md step 4); never mock it. A state that cannot be made real at all (the UI never offers it, or the engine cannot hold that data) becomes a claim with `"backend": "impossible"` and a reason, is reported Blocked, and its feature gets a `gap: <reason>` entry.

## `coverage` in `plan.json`

A map from each feature or interaction to its cases. Every claim and finding id in a case string is linked to its result in the report. A case covered by an earlier run may be listed by its id with the run named. A feature that cannot be covered gets `"gap: <why>"`.

```json
"coverage": {
  "All Actuals toggle": ["C8 off (default)", "C9 on", "C10 on then off again", "C11 help tooltip"],
  "Chart point tooltip": ["C13 forecast date", "C14 actuals-only date", "C15 nine rows, two columns (mock)", "C21-C25 date per granularity"],
  "Forecast versions (cardinality)": ["C16 three versions (mock)", "C17 a version picked in the sidebar (mock)"],
  "Too-fine granularity error": ["gap: the selector only offers native or coarser tiers"]
}
```

## Worked example: what PR #107's first run missed

The first run (2026-10-14, `synapse-pr107-20261014-1732`) wrote claims from the PR body only, and reported "not covered" for five things a user of the new Overview does. The user sent it back. Each one is a matrix row above:

The follow-up run is `synapse-pr107-20261014-2150` (19 cases: 10 pass, 8 needs human, 1 fail).

| Missed | Matrix row | What the follow-up run did |
| --- | --- | --- |
| All Actuals was checked only as "the switch is enabled" | Toggle: both states with the result | Off, on, off again, each with a screenshot of the chart. The range caption moved from `Mar 21, 2012 – Mar 23, 2012` to `Jan 2, 2012 – Mar 23, 2012` and back; one new request (`include_prior_actuals: true`) going on, none coming off | <!-- pragma: allowlist secret -->
| No tooltip was hovered | Every tooltip the diff adds | Both help icons, the chart hover card on a forecast date and on an actuals-only date, and the two-column card past 8 rows |
| "No local project has more than one version" | Cardinality, mock when the engine lacks it | onestream_db confirmed 1 `PredictionCall` at most per `FOR_*`; the mock added versions #2 to #6 to project 7 |
| One working challenger only | Cardinality: several, plus an empty one | Mock gave projects 2 and 8 a version each (three working challengers); live project 2 with no versions became the "zero" case |
| Granularity was not changed | Every option of the selector | Daily, Weekly, Monthly, Quarterly, Yearly: URL, request body, caption, hover date each |

That run also found three things the description-only run could not, each reproducible 3 of 3:

- legend labels truncate before the version name once a project has several versions, so the entries read the same (cardinality: several versions, mocked);
- a single-period chart (Weekly and coarser here) shades the whole range slider as outside the selection (every option of the granularity selector);
- during the initial load the chart says "Select a forecast version to see its timeline." while a version is already in the URL (seen while screenshotting the tooltip cases).
