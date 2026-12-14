# Where the evidence lives

Search with `rg` and explicit paths. These repos are large, and a whole-repo `Get-ChildItem -Recurse` takes minutes.

## SensibleAI Forecast (FOR)

| What | Where |
| --- | --- |
| Dashboard labels, dialogs, parameters | `ais-for\project\Application Workspaces\Workspaces\AIS SensibleAI Forecast (FOR)\Maintenance Units\SensibleAI Forecast (FOR)\Dashboard Components\` |
| Solution C# | `Workspace Assemblies\` under the same maintenance unit |
| Embedded guide (do not edit) | `...\Dashboard Files\HelpFile_FORH.pdf.xml` |
| Engine behavior: metrics, data-point thresholds, model lists, defaults | `ai-xperiflow\xperiflow` (Python) |
| React screens and their requirements | see [Is the screen rolled over?](#is-the-screen-rolled-over) |

## Xperiflow Administration Tools (XAT)

| What | Where |
| --- | --- |
| Dashboard labels, dialogs, parameters | `ais-xperiflow-administration-tools\XAT\Application Workspaces\Workspaces\AIS Xperiflow Administration Tools (XAT)\Maintenance Units\Xperiflow Administration Tools (XAT)\Dashboard Components\` |
| Solution C# | `Workspace Assemblies\` under the same maintenance unit |
| Embedded guide (do not edit) | `...\Dashboard Files\H_HelpFile_XAT.pdf.xml` |
| Roles, permission types, limits, scopes | `ai-xperiflow\xperiflow` (the security model behind XAT), and `xperiflow-business-rules` for the C# clients |

XAT is not being rolled over to React. Skip step 7.

## Finding a label

Search the whole maintenance unit for the label as the app shows it, then as the guide gives it. Labels live in both the component XML and the C#:

```powershell
rg -n -F "Assign Identities" "<maintenance unit>"
```

- FOR: "Retrain with Newest Data" is in `Dashboard Components\ComboBox\cbx_EUSP_IncludeSoftTrain_FORUSP.xml` and in `Workspace Assemblies\FOR\Files\Factory\Services\WsXFBRStringService.cs`.
- XAT: dialogs are DialogFlow C# under `Workspace Assemblies\XAT\Files\Frameworks\DialogFlow\` (for example `IdentityInnerOptionDialogFlows\GroupDialogFlows.cs` for Assign Identities), not dashboard XML.

When neither has it (a value assembled at run time or read from Xperiflow), cite Sage's screenshot, marked `kind: app`.

## Is the screen rolled over?

A FOR screen is in Synapse when its route is in `synapse\src\features\forecast-project-layout\project-nav.ts` and a `synapse\src\features\forecast-<screen>\` folder exists. Its requirements are in the rollover packet `synapse\docs\worklog\*-rollover-<screen>\` (`requirements.yaml`, `evidence\mock\requirements.yaml`), and acceptance tests cite them by id (`R-SCEN-59`). A requirement there settles intent for that screen.

## Sage's own evidence

Each finding PDF holds the guide crop, app close-ups, the value read from the page (for example `#fa-analysis-granularity-dropdown.value = "Daily"`), the steps, and a suggested fix. Cite it as `kind: app`, with the file name and the screenshot or read.
