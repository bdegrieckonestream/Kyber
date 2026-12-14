# Triage rules

## Classes and evidence

| Class | What disagrees | Governing evidence |
| --- | --- | --- |
| `internal` | The guide with itself: typo, garbled sentence, stray text, copy-paste of another section, old product name, broken running header | The guide text alone |
| `label` | The guide's name for a page, button, dialog, field, option, or status, and the app's | The label in the solution source (dashboard component XML, or the React component's text), and Sage's screenshot |
| `fact` | A number, threshold, list, enumeration, default, or formula | The code that computes or defines it: C# for the solution, Xperiflow for the engine (metrics, thresholds, model lists), XBR for shared rules |
| `behavior` | What happens when the user acts | The code path, plus intent: a React requirement (`R-*`), or a commit or ticket that records a deliberate change |
| `missing` | The app has a step, field, option, or section the guide does not describe | The solution source shows it is reachable by users |

An `internal` finding where two pages give different numbers or behaviors (300 vs 500 data points) is a `fact` or `behavior` finding: the guide cannot settle which page is right.

## Verdicts

| Verdict | When |
| --- | --- |
| `fix-guide` | The evidence shows the app (or the math) is right, or the finding is `internal` |
| `fix-app` | The guide describes the intended behavior and the app does not do it, shown by a requirement or the product owner. Also when guide steps lead the user into a product defect (XAT M3 into defect #87) |
| `ask-pm` | The product's intent cannot be settled from the evidence |
| `defer-rollover` | FOR only: a `procedure` item on a screen already in Synapse |
| `not-found` | The quote is not in the pinned guide after checking for extraction artifacts. Report it; do not call it fixed |
| `not-a-problem` | Sage itself says so (G55), or the evidence shows guide and app agree |

Rules by class:

- **`label`**: the app wins, because the user reads the app. If the label itself is wrong (a typo, or inconsistent with its sibling labels, like "Scheduled Job Limit Creation" among "... Permission" types), keep `fix-guide` and add a `ui_ticket` suggestion. This is GitLab's rule for UI text in docs.
- **`fact`**: the code wins when it defines the value. Cite the constant or the computation. If the code has no single value (a heuristic the guide summarizes), the verdict is `ask-pm`.
- **`behavior`**: the code shows what the product does today. It wins only when intent is on record: a React requirement, or a commit or ticket that changed the behavior deliberately (cite it, from `git log -L` or blame on the line). Otherwise `ask-pm`, with a recommendation.
- **`missing`**: `fix-guide` (add the description). If the feature looks deliberately hidden (admin-only, internal, behind a flag), `ask-pm`.

Each `ask-pm` item in `pm-questions.md` gives the question, option A (change the guide to match the app) and option B (change the app to match the guide), what each changes for customers, and the recommendation with its reason.

## Root causes

| Root cause | Meaning |
| --- | --- |
| `rename-not-propagated` | The app renamed something; the guide kept the old name somewhere |
| `feature-undocumented` | A feature, field, or option shipped without guide text |
| `behavior-changed` | The app's behavior changed after the guide was written |
| `copy-paste` | A section was copied from another and not adapted |
| `editing-error` | Typo, grammar, garbled or truncated sentence |
| `self-contradiction` | Two places in the guide disagree, independent of the app |
| `never-accurate` | The evidence shows the guide was wrong when written |
| `not-determined` | The evidence does not show which |

## findings.yaml

```yaml
schema: guide-triage/v0
solution: XAT
guide: { file: 'XAT_PV9.3.0_SV2.6.0_Guide.pdf', sha256: '...', version: 'SV2.6.0', printed_page_offset: 6 }
app_version: 'XAT-SV260-XPFv4.4.0-PV930'
sage_report: { folder: '...', date: '2026-10-23' }
findings:
  - id: W13                     # Sage's id
    sage_file: 'Defect-126-XAT-Guide-W13-UnsetLimitIsEnvironmentLimitNot.pdf'
    title: 'Unset limit is the environment limit, not unlimited'
    quotes:
      - { text: 'left unlimited if not set', printed_page: 37, quote_status: found }
    app_observed: 'Create Permission shows Environment Limit (60) when no value is set (Sage screenshot 2)'
    class: behavior
    evidence:
      - { kind: code, ref: '<file>:<line>', says: '...' }
      - { kind: inferred, says: '...' }
    verdict: ask-pm
    recommendation: 'fix-guide: the environment limit is the documented fallback in the code comment at <file>:<line>'
    fix: null                   # for fix-guide: { replace: '...', with: '...', also_on_pages: [ ... ] }
    ui_ticket: null
    content_kind: reference     # FOR only
    screen_in_synapse: null     # FOR only: true, false, or null
    root_cause: not-determined
```

## Packet

```
docs/worklog/YYYY-MM-DD-guide-triage-<code>/
  findings.yaml        every finding, the source of the files below
  report.md            for the guide editor
  pm-questions.md      ask-pm items
  product-defects.md   fix-app items as draft tickets (not filed)
  guide-text/          output of guide_text.py extract
```

`report.md` sections, in order:

1. **Pins**: guide file, version, sha256, the app version Sage audited, and whether they match.
2. **Summary**: counts by verdict and by root cause, with one sentence on what the root causes say about prevention.
3. **Guide edits**: every `fix-guide` item sorted by printed page, each with the Sage id, the current text verbatim, the replacement text, every other page the same text appears on, and the evidence in one line.
4. **Deferred to React** (FOR): `defer-rollover` items grouped by screen.
5. **Not found and not a problem**: each with the reason.

`product-defects.md` gives each `fix-app` item a title, steps to reproduce from Sage's report, expected (with the guide page or requirement), actual, evidence, and the guide warning to add until the fix ships.
