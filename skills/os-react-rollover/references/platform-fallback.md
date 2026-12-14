# Platform fallback: finding the code by text search

Use this where Lens v0 cannot route: named business-rule bindings (`unroutable`), VB.NET, data-management tasks (dropped with no unknown), single-file `ApplicationWorkspaces.xml` extracts (not read), and `not_indexed` boundaries. It works for any OneStream dashboard. Source: P1 Section 13.3 (verified against platform source) and ledger row 52.

Always search with `rg` in the shell and explicit absolute paths. Do not use the Cursor Grep or Glob tools for this: they can ignore the path and search every workspace root, including mock folders. PowerShell 5.1 quoting and long-path rules: [lens-and-scripts.md](lens-and-scripts.md#powershell-51-hygiene).

## 1. Find the task string and its type

Each entry point that reaches code, with its grammar:

| Entry point | XML fields | Grammar | Reaches |
| --- | --- | --- | --- |
| Component server task | `selectionChangedTaskType` = `ExecuteDashboardExtenderBusinessRule` (or `...BRStageServer`, `...BRConsServer`, `...BRDataMgmtServer`); string in `selectionChangedTaskArgs` | `{RuleName}{Function}{k=v,...}` (three groups) | Component service, or Dashboard Extender rule with `FunctionType = ComponentSelectionChanged` |
| Data-management task | `selectionChangedTaskType` = `ExecuteDataManagementSequence` | `{SequenceName}{k=v,...}` (two groups) | Queued, asynchronous job; its steps name rules |
| Finance task | `Calculate` ... `ForceConsolidateWithLogging` | `{memberScript}` (one group) | Platform calculation |
| Finance custom calculate | `ExecuteFinanceCustomCalculateBR` | `{RuleName}{Function}{k=v}` | Finance rule |
| Dashboard load | `loadDashboardTaskType`; string in `loadDashboardTaskArgs` | Three groups (unverified) | Dashboard Extender, `FunctionType = LoadDashboard` |
| SQL table editor save | `SaveDataTaskArgs` | Three groups (unverified) | Dashboard Extender, `FunctionType = SqlTableEditorSaveData` |
| Data adapter | `commandType` = `Method` with `methodType="BusinessRule"` | `{RuleName}{DataSetName}{k=v,...}` | Data set service or Dashboard Data Set rule. Other method types (`Users`, `Members`, ...) are platform queries with no solution code |
| Text function | `XFBR(...)` / `BRString(...)` in any text property | `XFBR(RuleName, Function, k=v,...)` | XFBR string service or Dashboard String Function rule |

Also note client-side effects with no server task: `selectionChangedSaveType` (saves data) and `selectionChangedPovActionType` (changes the user's POV).

```powershell
rg -n "selectionChangedTaskArgs|loadDashboardTaskArgs|SaveDataTaskArgs|methodQuery|XFBR\(|BRString\(" "<solution export dir>"
rg -n --fixed-strings "<component or dashboard name>" "<solution export dir>"
```

For a single-file extract, search the one file and read the surrounding element by line range.

## 2. Route the rule name

- `WS`, `WSMU`, `Workspace.<ws>.WS`, `Workspace.Current.WS`, `Workspace.<ws>.<mu>.WSMU`, `Workspace.Current.Current.WSMU` go to the **workspace assembly service** of that workspace or maintenance unit (`wsAssemblyService` on the maintenance unit or workspace). Find the class implementing the matching `IWsas*` interface (`IWsasComponent`, `IWsasDashboard`, `IWsasDataSet`, `IWsasXFBRString`, `IWsasSqlTableEditor`, `IWsasDynamicDashboards`, `IWsasTableView`, `IWsasDynamicGrid`, ...).
- **Any other name is a classic business rule** of the type the entry point implies. Find its file:

```powershell
rg -n "BusinessRule\.DashboardExtender\.<RuleName>|BusinessRule\.DashboardDataSet\.<RuleName>|BusinessRule\.DashboardStringFunction\.<RuleName>" "<solution repo>" -g "*.cs" -g "*.vb"
rg -l --fixed-strings "<RuleName>" "<solution repo>" -g "*.cs" -g "*.vb" -g "*.xml"
```

The entry method is `Main(si, globals, api, args)`; the argument type (`DashboardExtenderArgs`, `DashboardDataSetArgs`, `DashboardStringFunctionArgs`) gives its role. Dispatch reads `args.FunctionType`, `args.FunctionName`, and `args.NameValuePairs`.

## 3. Find the branch

Search the function and option literals inside the rule's file (C# or VB.NET alike):

```powershell
rg -n --fixed-strings "<Function>" "<rule file>"
rg -n --fixed-strings "<option value>" "<rule file>"
```

Read the branch by line range. Record what it does at the platform level:

- `BRApi` calls by area (`BRApi.Database`, `.Dashboards`, `.Utilities`, `.Security`, `.Workflow`, `.Finance`, `.TaskActivity`, `.ErrorLog`).
- SQL text and every table it names.
- Result writes on `XFSelectionChangedTaskResult`: `ModifiedCustomSubstVars`, `ModifiedCustomSubstVarsForLaunchedDashboard`, `ModifiedSelectionChangedUIActionInfo` / `ModifiedSelectionChangedNavigationInfo` with their `Change*` flags, and `ShowMessageBox` with `Message`.
- Jobs: `BRApi.Utilities.QueueDataMgmtSequence`, `StartDataMgmtSequence`, `ExecuteDataMgmtSequence`.
- Outbound HTTP (`HttpClient`, `WebRequest`).
- Calls into other code: follow them if the source is on disk; otherwise record a boundary named by its symbol.

For a data-management task, find the sequence and its steps (`DataManagementSequence`, `DataManagementStep`); a step with `stepType="ExecuteBusinessRule"` names `BusinessRuleName` and `Parameters`, which route the same way.

## 4. Record it

- Evidence: `found_by: manual`, `layer: platform`, with path and lines.
- LR wording at the platform level: "WHEN the user clicks X, THE SYSTEM SHALL run Dashboard Extender rule `R`, function `F`, option `O`, which ..." with `naming: structural`. Do not name a business purpose the code does not state.
- Confidence: high for declarative XML facts and enum values; medium for code facts recognized by a platform symbol; low (`inferred`) for anything resting on a boundary or a name.
- Each gap is an `Unknown` with a reason: `named_rule_source_missing`, `vb_source_not_indexed`, `task_args_grammar_unknown`, `monolithic_extract_not_read`, `trace_boundary`, or `runtime_only`.

## 5. Not Lens facts, even on an AIS page

Routing works on a `{WSMU}` page, yet both first runs needed source reads for behavior the Lens does not model. **Read the page's own view-model, page definitions, and helper classes whole** (they are small next to the dossier), then search for these in the page's folder and in `src` for the callees. Prepare already runs the code patterns below over the page folder and over the members its own actions reach, in one `rg` call (`lens-runs/run-NN/09-source-scan.txt`), and extracts the XML attributes for the page's own components, dashboards, and bound parameters (`07-xml-literals.txt`); search by hand only for what those miss.

| What | Why it matters | Pattern (`rg -n`, single quotes, explicit path) |
| --- | --- | --- |
| Message boxes | Success and result messages (`ShowMessageBox = true` with `Message`) | `'ShowMessageBox|\.Message\s*='` |
| UI-action stops | A refused save that keeps the dialog open | `'StopUIAction'` |
| Dialog cancel by result | `DashboardForDialog = string.Empty` cancels the dialog | `'DashboardForDialog\s*='` |
| Session state | Hidden coupling (selection kept in session, read by a data adapter) | `'SetSessionStateValue|GetSessionStateValue|CacheUtil\.'` |
| Platform reads | Role and setting checks | `'BRApi\.(Security|Dashboards|Utilities|Database)\.'` |
| Row filters | Which rows a grid shows | `'DataTable\.Select|\.Select\(\s*\$?"'` (read the hit) |
| Constant message sets | A runtime-valued message that is one of a callee's constants | read the callee's `return` statements |
| Grid formats | Column headers and formats | `'ColumnFormat|columnFormat'` in the component XML |
| Display items | Radio and combo labels | `'displayItems'` in `Dashboard Parameters/*.xml` |
| Captions and dialog size | Dialog titles, size | `'pageCaption|DialogWidth|DialogHeight'` in `Dashboard Groups/*.xml` |
| SQL table editor | Direct platform writes with no server task | `'TableName|WhereClause|AllowInserts|AllowUpdates|AllowDeletes|SaveDataTaskType'` in the editor component XML |
| BI Viewer content | Card captions, items, bindings; data binds by table name | `scripts/decode_biviewer.py` on the component XML |
| Cross-page reuse | Another page's parameter drawing from this page's data set | `rg -n -F '{Option=<data set option>}'` over `Dashboard Parameters` and `Data Adapters` |

Record each hit as `found_by: manual` evidence with path and lines.
