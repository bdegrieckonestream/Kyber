---
name: os-guide-triage
description: Draft. Triage a Sage solution guide audit (guide vs app discrepancy reports, one PDF per finding) for a OneStream solution such as SensibleAI Forecast (FOR) or Xperiflow Administration Tools (XAT). For each finding, decide whether the guide or the product is wrong from code and requirement evidence, write exact replacement text for guide fixes, draft product defects, and list the intent questions for the product owner. Produces a report only; never edits the guide. Use when the user hands over a Sage guide report folder, asks "is the guide or the code right", or asks to triage user guide / solution guide issues.
metadata:
  kyber-version: "1"
  origin: personal
---

# Solution guide triage

Turn a Sage guide audit into decisions a guide editor, an engineer, and the product owner can act on. Sage finds where the guide and the app disagree; this skill decides which side is wrong, with evidence, and never decides product intent on its own.

Output is a report. The guide's only source is its PDF, so nothing here edits the guide, the dashboard `HelpFile_*.pdf.xml`, Confluence, or dev.onestream.com.

## Inputs

Ask for anything missing before starting:

| Input | Example |
| --- | --- |
| Sage report folder | `C:\Users\<you>\Downloads\XAT USER GUIDE ISSUES 2\XAT USER GUIDE ISSUES` (`Defect-*.pdf`, `G*.pdf`, and a summary PDF when there is one) |
| Guide PDF Sage audited | `XAT_PV9.3.0_SV2.6.0_Guide.pdf` |
| Solution source | `ais-for`, `ais-xperiflow-administration-tools` (paths in [references/evidence-sources.md](references/evidence-sources.md)) |
| Printed-page offset | The report states it ("PDF page = printed + 6") |

One-time setup: `python -m pip install pypdf`.

## Procedure

### 1. Pin versions

Read the summary PDF (or the first finding) for the guide name and version and the app's solution version (for example `XAT-SV260-XPFv4.4.0-PV930`). Extract the guide you were given:

```powershell
python <skill>\scripts\guide_text.py extract "<guide.pdf>" "<packet>\guide-text"
```

The guide's `SVx.y.z` must match the version Sage audited. If it does not, stop and ask for the matching guide. A finding missing from another version is not fixed; the guide content differs. For example, the XAT SV2.5.0 guide never mentions the Operator role, which Sage's SV2.6.0 findings W1, W5, T2 and T5 are about.

### 2. Inventory

Read every finding PDF and write one entry per finding in `findings.yaml` ([schema](references/triage-rules.md#findingsyaml)): Sage id, title, guide pages, every guide quote, what Sage saw in the app, and Sage's suggested fix. Copy Sage's suggestion as a suggestion, not a verdict.

For more than about 15 findings, split them into batches of about 10 and give each batch to a subagent with this file and [references/triage-rules.md](references/triage-rules.md). Each subagent writes `findings.batch-NN.yaml`; merge the batches and check that every Sage id appears exactly once.

### 3. Re-find every quote

```powershell
python <skill>\scripts\guide_text.py find "<packet>\guide-text" "<quote>" --offset <n>
```

A quote must be found in the pinned guide before anything is decided about it. Record the printed page from the script, not Sage's. A quote that is not found gets `quote_status: not-found`; check for a PDF text-extraction artifact (hyphenation, ligatures, a table cell) before you suspect Sage.

### 4. Classify and find the governing evidence

Give each finding one `class` and gather the evidence its class needs, using the [rules](references/triage-rules.md#classes-and-evidence) and the [source map](references/evidence-sources.md). Cite file and line for code; quote requirement ids (`R-SCEN-12`) for React screens; cite the Sage screenshot or page read for app observations. Mark anything you inferred as `inferred`.

### 5. Decide the verdict

Apply the [verdict rules](references/triage-rules.md#verdicts). In short:

- Labels: the app wins. Fix the guide, and suggest a UI ticket when the label itself is wrong.
- Numbers, lists, defaults: the code that computes them wins.
- Behavior: the code shows what the product *does*, not what it *should* do. Without a requirement or a commit that records a deliberate change, the verdict is `ask-pm`. The product owner decides intent.
- Guide steps that walk the user into a product bug: fix the app, and note the guide warning to add until it ships.

### 6. Write the fix and sweep the guide

For `fix-guide`, write the exact replacement text, using app labels verbatim. Then search the whole guide for the wrong term or claim and list every page it is on:

```powershell
python <skill>\scripts\guide_text.py find "<packet>\guide-text" "<wrong term>" --offset <n> --all
```

Sage often reports one page of a term that recurs. One rename, every page.

### 7. Tag for the React rollover (FOR only)

Tag `content_kind` (`concept`, `procedure`, `reference`) and whether the finding's screen is already in Synapse ([how to tell](references/evidence-sources.md#is-the-screen-rolled-over)). Decision of 2026-10-27: fix concepts, wrong behavior, and typos in the PDF now. Procedure items on rolled-over screens get `defer-rollover`; they go into that screen's React help instead.

### 8. Tag the root cause

Give each finding a `root_cause` ([list](references/triage-rules.md#root-causes)). The counts by root cause are what show how to prevent the next round, so do not skip it when the fix is obvious.

### 9. Write the packet and stop

Write the packet ([layout](references/triage-rules.md#packet)) to `docs/worklog/YYYY-MM-DD-guide-triage-<code>/` in this repo, or the path the user gives. Then reply with the summary counts, the links to `report.md`, `pm-questions.md`, and `product-defects.md`, and the version-pin result. Append any hiccup with the skill itself to [feedback.md](feedback.md).

## Guardrails

- **Report only.** Never edit the guide PDF, `HelpFile_*.pdf.xml`, Confluence, `onestreamdev-docs`, or product code.
- **Never decide intent.** When evidence does not settle what the product should do, the verdict is `ask-pm`, with both options worded and what each would change.
- **Quotes come from the pinned guide.** Use `guide_text.py find` output, never Sage's text alone or memory.
- **Live app is read-only and needs consent in this session.** Prefer Sage's evidence. When a live check is needed, open dialogs and close them with Cancel; never save, run, or delete.
- **Nothing leaves the machine without approval.** Draft Jira tickets in `product-defects.md`; do not create them, comment on them, or message anyone.
- **Evidence over invention.** Cite file and line, label inferred values, and say "not determined" rather than guess.
