<#
.SYNOPSIS
  Kyber's one-command cloud pull: runs xperiflow's pull_from_cloud and, when the environment's storage SAS resolves,
  copies the containers with that SAS. xperiflow is not changed.

.DESCRIPTION
  The SAS is CLOUD_STORAGE_SAS_<ENV>, else the secret CLOUD-STORAGE-SAS-<ENV> in kvaisqa2 (checked by id here; the
  copy reads it).
  With a SAS: runs the pull with --skip-container-copy (databases, SystemInfo and reference rewrites; no storage
  network rule and no storage key listing), then pull_containers.py lists the containers the pulled SystemInfo rows
  name, with the checkout's own config and naming code, and cloud_storage_copy.ps1 copies each cloud container into
  its local container in the .env storage account.
  Without one: runs the pull as it is, and the pull copies storage itself (account-key SAS or OAuth).
  Arguments after the named ones go to the pull unchanged. With --skip-container-copy, --copy-via-caller-vm or
  --dry-run among them, Kyber copies nothing itself. To redo only the copy after it fails, rerun with --skip-import.
  Run at the checkout's root with the pull's Python: -Python, else the pyxperiflow conda env (the active one, else
  the one `conda env list` names), else python on PATH. Exits 1 when the pull or the copy
  fails, after printing the step and its fix.
  On Linux, and on a Windows Cursor cloud agent (where xperiflow's import would add a SQL firewall rule), -Platform auto
  picks Kyber's import; -Platform windows forces xperiflow's and -Platform linux Kyber's. Kyber imports first:
  linux_import.py acquires the bacpacs, backs up and drops the local DBs, imports them with the Linux sqlpackage over
  SQL authentication (.env's SQL_USER, a sysadmin such as the Docker stack's sa) and runs the pull's remap, SIMPLE
  recovery and warm-up with that login. Then the pull runs with --skip-import, and engine_pointers.py points the
  pulled projects at container.env's SQL server when the engine runs in xperiflow's Docker stack. The sqlpackage is -SqlPackage, else
  $env:SQLPACKAGE, on Windows the checkout's bin copy, sqlpackage on PATH or ~/sqlpackage; when the checkout has no
  bin/**/sqlpackage.exe, a link to it (on Windows a copy of its folder) is made there, because the pull looks for that
  file even with --skip-import. SQL Server must be 2025 or later (VECTOR columns) and accept SQL logins. With --skip-import given, Kyber
  imports nothing.
  On Linux, Kyber's import first sets the machine up with linux_bootstrap.py prepare (skip it with -NoBootstrap): the
  feed token it needs (one FAIL naming the team secrets that would do), the tools, Docker, xperiflow's
  container.env and .env, the checkout's .venv (the default -Python), and SQL Server 2025 plus Azurite from xperiflow's
  docker/mounted-app stack. Without .env.cloud.<env> it runs cloud_pull_secrets.ps1 write and removes the file at the
  end. After the copy, linux_bootstrap.py engine builds and starts the engine and checks it lists the pulled projects.
  Several projects from one environment go into one stack: -ProjectIds (alias -Projects) takes IDs and project names,
  comma-separated or as a list, and pull_plan.py resolves each name to its ID in the cloud framework. With Kyber's
  import it skips a project the stack already holds from this environment (kyber-stack.json in the pull's work folder,
  checked against the local DBs): when every requested project is there, nothing is imported or pulled and only the
  engine check runs. Otherwise only the new projects' FOR_<id> DBs and the shared DBs are imported, the pull keeps
  every project the stack holds (its subset-cleanup deletes any framework project not in --project-ids), only the new
  projects' containers are copied, and the engine check lists every kept project.

.EXAMPLE
  & <skill>\scripts\cloud_pull.ps1 -Xperiflow /agent/repos/xperiflow -SourceEnv aistage-ais1 -Projects 13,PD_SAGE_FOR_proj_20261214_pb2t
.EXAMPLE
  & <skill>\scripts\cloud_pull.ps1 -Xperiflow C:\src\xperiflow -SourceEnv aistage-ais1 -ProjectIds 12,15
.EXAMPLE
  & <skill>\scripts\cloud_pull.ps1 -Xperiflow C:\src\xperiflow -SourceEnv aistage-ais1 -ProjectIds 12 --skip-import
#>
#Requires -Version 7
param(
  [Parameter(Mandatory)][string]$Xperiflow,
  [Parameter(Mandatory)][string]$SourceEnv,
  [Parameter(Mandatory)][Alias('Projects')][string[]]$ProjectIds,
  [string]$Python,
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [ValidateSet('auto', 'windows', 'linux')][string]$Platform = 'auto',
  [string]$SqlPackage,
  [switch]$NoBootstrap,
  [Parameter(ValueFromRemainingArguments)][string[]]$PullArgs
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force
Import-Module (Join-Path $PSScriptRoot 'CursorEgress.psm1') -Force

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-16} {2}' -f $Level, $What, $Detail) }
$script:wroteCloudEnv = $false  # pragma: allowlist secret
function Finish([int]$Code) {
  if ($script:wroteCloudEnv) {
    & (Join-Path $PSScriptRoot 'cloud_pull_secrets.ps1') remove -Xperiflow $Xperiflow -SourceEnv $SourceEnv -Map $Map | Out-Null
    Report OK 'env file' ".env.cloud.$SourceEnv removed"
  }
  exit $Code
}
function Stop([string]$What, [string]$Detail) { Report FAIL $What $Detail; Finish 1 }
function Complete {
  if ($kyberImport -and -not $dry) {
    & $Python (Join-Path $PSScriptRoot 'pull_plan.py') record --xperiflow $Xperiflow --source-env $SourceEnv --projects $ids
    if ($LASTEXITCODE -ne 0) { Report WARN 'stack' 'could not write the stack record (above); the next pull imports these projects again' }
  }
  if ($bootstrap -and -not $dry) {
    & $bootPython (Join-Path $PSScriptRoot 'linux_bootstrap.py') engine --xperiflow $Xperiflow --project-ids $ids
    if ($LASTEXITCODE -ne 0) { Finish 1 }
  }
  Finish 0
}
function Find-PyxperiflowPython {
  # A conda env keeps its interpreter at the root on Windows and under bin/ elsewhere.
  $rel = if ($env:OS -eq 'Windows_NT') { 'python.exe' } else { 'bin/python' }
  $roots = @()
  if ($env:CONDA_PREFIX -and (Split-Path $env:CONDA_PREFIX -Leaf) -eq 'pyxperiflow') { $roots += $env:CONDA_PREFIX }
  $conda = @($env:CONDA_EXE, (Get-Command conda -ErrorAction SilentlyContinue | Select-Object -First 1).Source) | Where-Object { $_ -and (Test-Path $_ -PathType Leaf) } | Select-Object -First 1
  if ($conda) {
    try { $roots += @((& $conda env list --json 2>$null | Out-String | ConvertFrom-Json).envs | Where-Object { (Split-Path $_ -Leaf) -eq 'pyxperiflow' }) } catch { }
  }
  $roots | ForEach-Object { Join-Path $_ $rel } | Where-Object { Test-Path $_ -PathType Leaf } | Select-Object -First 1
}

$onWindows = $env:OS -eq 'Windows_NT'
$cloudAgent = Test-CursorCloudAgent
# Off Windows, and on any cloud agent (xperiflow's Windows import adds a SQL firewall rule), Kyber imports over SQL authentication.
$kyberImport = if ($Platform -eq 'auto') { -not $onWindows -or $cloudAgent } else { $Platform -eq 'linux' }
$refs = @($ProjectIds | ForEach-Object { "$_" -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ } | Select-Object -Unique)
$ids = $refs -join ','
$newIds = $ids
$importIds = $ids
$passed = @($PullArgs | Where-Object { $_ })
$dry = $passed -contains '--dry-run'
$bootstrap = $kyberImport -and -not $onWindows -and -not $NoBootstrap
if (-not (Test-Path (Join-Path $Xperiflow 'environment/cloud_sync'))) { Stop 'xperiflow' "$Xperiflow has no environment/cloud_sync; check out a branch with the cloud pull" }
$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
if ($plan.Refusal) { Stop 'environment' $plan.Refusal }
if ($bootstrap) {
  $bootPython = (Get-Command python3 -ErrorAction SilentlyContinue | Select-Object -First 1).Source
  if (-not $bootPython) { Stop 'bootstrap' 'no python3 on PATH to run linux_bootstrap.py; install python3, or set the machine up by hand and pass -NoBootstrap' }
  & $bootPython (Join-Path $PSScriptRoot 'linux_bootstrap.py') prepare --xperiflow $Xperiflow @(if ($dry) { '--dry-run' })
  if ($LASTEXITCODE -ne 0) { Finish 1 }
  $venv = Join-Path $Xperiflow '.venv/bin/python'
  if (-not $Python -and (Test-Path $venv)) { $Python = $venv; Report OK 'python' "$venv (the checkout's .venv)" }
}
if (-not (Test-Path (Join-Path $Xperiflow ".env.cloud.$SourceEnv"))) {
  if (-not $bootstrap) { Stop 'env file' "no .env.cloud.$SourceEnv in $Xperiflow; run cloud_pull_secrets.ps1 write first" }
  & (Join-Path $PSScriptRoot 'cloud_pull_secrets.ps1') write -Xperiflow $Xperiflow -SourceEnv $SourceEnv -Map $Map
  if ($LASTEXITCODE -ne 0) { Stop 'env file' "cloud_pull_secrets.ps1 write could not write .env.cloud.$SourceEnv (above)" }
  $script:wroteCloudEnv = $true  # pragma: allowlist secret
}
if (-not $Python) {
  $Python = Find-PyxperiflowPython
  if ($Python) { Report OK 'python' "$Python (the pyxperiflow conda env)" }
  else { $Python = 'python'; Report WARN 'python' 'no pyxperiflow conda env found (CONDA_PREFIX, conda env list); using python on PATH. Pass -Python with the env''s interpreter if the pull fails to import' }
}

if ($kyberImport -or @($refs | Where-Object { $_ -notmatch '^\d+$' }).Count) {
  $planArgs = @('plan', '--xperiflow', $Xperiflow, '--source-env', $SourceEnv, '--projects', ($refs -join ','))
  if ($kyberImport) { $planArgs += '--local' }
  if ($passed -contains '--force-export') { $planArgs += '--force' }
  if ($passed -contains '--skip-import') { $planArgs += '--resume' }
  Push-Location $Xperiflow
  try { $planned = @(& $Python (Join-Path $PSScriptRoot 'pull_plan.py') @planArgs 2>&1 | ForEach-Object { "$_" }); $code = $LASTEXITCODE } finally { Pop-Location }
  if ($code -ne 0) { $planned | ForEach-Object { Write-Output $_ }; Finish 1 }
  $planned | Select-Object -SkipLast 1 | ForEach-Object { Write-Output $_ }
  try { $projectPlan = ($planned | Select-Object -Last 1) | ConvertFrom-Json } catch { Stop 'projects' "pull_plan.py printed no plan: $(($planned | Select-Object -Last 1))" }
  $ids = @($projectPlan.keep) -join ','
  $newIds = @($projectPlan.new) -join ','
  $importIds = @($projectPlan.import) -join ','
  if (-not $projectPlan.pull) { Complete }
}

$own = @($passed | Where-Object { $_ -in '--skip-container-copy', '--copy-via-caller-vm' })
$kyberImports = $kyberImport -and $passed -notcontains '--skip-import'

if ($kyberImport) {
  $found = Find-KyberSqlPackage -Xperiflow $Xperiflow -Given $SqlPackage
  if (-not $found -and $onWindows) { Stop 'sqlpackage' 'no sqlpackage: pass -SqlPackage, set SQLPACKAGE, or unzip https://aka.ms/sqlpackage-windows into environment/cloud_sync/bin/sqlpackage' }
  if (-not $found) { Stop 'sqlpackage' "no Linux sqlpackage: $(if ($NoBootstrap) { 'drop -NoBootstrap to install it, ' })pass -SqlPackage, set SQLPACKAGE, or unzip https://aka.ms/sqlpackage-linux to ~/sqlpackage (chmod +x ~/sqlpackage/sqlpackage)" }
  $found = (Resolve-Path $found).Path
  $bin = Join-Path $Xperiflow 'environment/cloud_sync/bin'
  if (-not (Get-ChildItem $bin -Recurse -Filter 'sqlpackage.exe' -ErrorAction SilentlyContinue | Select-Object -First 1)) {
    New-Item -ItemType Directory -Force $bin | Out-Null
    if ($onWindows) {
      # A Windows sqlpackage.exe loads the DLLs beside it, so the pull's copy is the whole folder, not a link.
      Copy-Item (Split-Path $found) (Join-Path $bin 'sqlpackage') -Recurse -Force
      Report OK 'sqlpackage' "copied $(Split-Path $found) to $bin/sqlpackage, so the pull's preflight finds it instead of downloading an old build"
    } else {
      New-Item -ItemType SymbolicLink -Path (Join-Path $bin 'sqlpackage.exe') -Target $found | Out-Null
      Report OK 'sqlpackage' "linked $bin/sqlpackage.exe to $found, so the pull's preflight finds it instead of downloading the Windows build"
    }
  }
  $os = if ($onWindows) { "Windows$(if ($cloudAgent) { ' cloud agent' })" } else { 'Linux' }
  Report OK 'platform' "${os}: Kyber imports over SQL authentication (.env's SQL_USER) with $found, then the pull runs with --skip-import"
}

$sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv
if ($sasInfo.Sas) {
  $account = if ($plan.Values.Contains('CLOUD_STORAGE_ACCOUNT_NAME')) { $plan.Values['CLOUD_STORAGE_ACCOUNT_NAME'] } else { "sgds$($plan.Env)$($plan.Instance)" }
  $row = Test-CloudStorageSas -Sas $sasInfo.Sas -Source $sasInfo.Source -Account $account -Offline
  if ($row[0] -eq 'FAIL') { Stop $row[1] "$($row[2]). Fix or unset it to let the pull copy storage itself" }
} elseif (-not $own -and (Get-Command az -ErrorAction SilentlyContinue)) {
  $login = Connect-CloudPullAzure -OnlyIfSignedOut
  if ($login.Error) { Report WARN 'storage sas' "no $(Get-CloudStorageSasVar $SourceEnv), and kvaisqa2 can't be checked: $($login.Error)" }
  else {
    $sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv -Vault -IdOnly
    if ($sasInfo.Note) { Report WARN 'storage sas' $sasInfo.Note }
    if ($login.SignedInHere) { & az logout --username $env:AZURE_CLIENT_ID *> $null }
  }
}

$kyberCopies = $sasInfo.Sas -and -not $own
$runbook = Join-Path $PSScriptRoot '../references/azure-access-setup.md'
if ($cloudAgent -and -not $dry) {
  if (-not $kyberImport -and $passed -notcontains '--skip-import') { Stop 'firewall' "on a Cursor cloud agent Kyber never adds a SQL firewall rule, and xperiflow's Windows import (-Platform windows) adds one in its [preflight]. Leave -Platform at auto (Kyber's SQL-auth import adds none) or pass --skip-import (runbook: $runbook)" }
  if (-not $kyberCopies -and -not $own) { Stop 'firewall' "on a Cursor cloud agent Kyber never adds a storage network rule, and with no storage SAS for $SourceEnv the pull adds one. Set $(Get-CloudStorageSasVar $SourceEnv) or the kvaisqa2 secret $(Get-CloudStorageSasSecretName $SourceEnv), or pass --skip-container-copy (runbook: $runbook)" }
}
$pullCmd = @('-m', 'environment.cloud_sync.pull_from_cloud', '--source-env', $SourceEnv, '--project-ids', $ids) + $passed
if ($own) { Report OK 'mode' "pull with $($own -join ' ') as given; Kyber copies no storage" }
elseif ($kyberCopies) { $pullCmd += '--skip-container-copy'; Report OK 'mode' "pull the databases with --skip-container-copy, then copy the containers with the SAS from $($sasInfo.Source)" }
else { Report OK 'mode' "no storage SAS for $SourceEnv ($(Get-CloudStorageSasVar $SourceEnv) or kvaisqa2 $(Get-CloudStorageSasSecretName $SourceEnv)); the pull copies storage itself" }

if ($kyberImports) {
  $importArgs = @('--xperiflow', $Xperiflow, '--source-env', $SourceEnv, '--project-ids', $importIds, '--sqlpackage', $found)
  for ($i = 0; $i -lt $passed.Count; $i++) {
    if ($passed[$i] -in '--skip-shared-dbs', '--skip-datasources', '--force-export', '--dry-run') { $importArgs += $passed[$i] }
    elseif ($passed[$i] -eq '--import-parallelism' -and $i + 1 -lt $passed.Count) { $importArgs += '--import-parallelism', $passed[$i + 1] }
    elseif ($passed[$i] -like '--import-parallelism=*') { $importArgs += '--import-parallelism', ($passed[$i] -split '=', 2)[1] }
  }
  Push-Location $Xperiflow
  try { & $Python (Join-Path $PSScriptRoot 'linux_import.py') @importArgs; $code = $LASTEXITCODE } finally { Pop-Location }
  if ($code -ne 0) { Stop 'import' "linux_import.py exited $code (above); nothing after the import ran. Rerun after the fix: bacpacs already in environment/cloud_sync/work/bacpacs are reused" }
  $pullCmd += '--skip-import'
}

$shadowed = Get-ShadowedLocalSettings (Join-Path $Xperiflow '.env')
if ($shadowed.Count) { Report WARN 'local target' "the process environment sets $($shadowed.Keys -join ', ') to values other than .env's, and the pull's session would prefer them over .env; the pull gets .env's values (not shown)" }
$saved = @{}
foreach ($key in $shadowed.Keys) { $saved[$key] = [Environment]::GetEnvironmentVariable($key); [Environment]::SetEnvironmentVariable($key, $shadowed[$key]) }
Push-Location $Xperiflow
try { & $Python @pullCmd; $code = $LASTEXITCODE }
finally {
  Pop-Location
  foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key]) }
}
if ($code -ne 0) { Stop 'pull' "pull_from_cloud exited $code; see its output above (the how-to's Pitfalls cover most failures). Kyber copied no storage" }
Report OK 'pull' 'pull_from_cloud finished'
if ($kyberImport) {
  $pointerArgs = @('--xperiflow', $Xperiflow, '--source-env', $SourceEnv, '--project-ids', $ids) + @(if ($dry) { '--dry-run' })
  & $Python (Join-Path $PSScriptRoot 'engine_pointers.py') @pointerArgs
  if ($LASTEXITCODE -ne 0) { Stop 'engine pointers' 'the databases are pulled but the projects still name .env''s SQL server, which the Docker engine can''t reach (above); fix it and rerun with --skip-import' }
}
if (-not $kyberCopies) { Complete }
if ($dry) { Report OK 'copy' "dry run: after a real pull, the containers its SystemInfo rows name are copied with the SAS from $($sasInfo.Source)"; Complete }

$listed = & $Python (Join-Path $PSScriptRoot 'pull_containers.py') --xperiflow $Xperiflow --source-env $SourceEnv "--project-ids=$newIds" 2>&1
$text = @($listed | ForEach-Object { "$_" })
if ($LASTEXITCODE -ne 0) { Stop 'containers' "can't list the pulled containers: $(($text | Select-Object -Last 1)). Fix it, then rerun with --skip-import" }
try { $found = ($text | Select-Object -Last 1) | ConvertFrom-Json } catch { Stop 'containers' "pull_containers.py printed no container list: $(($text | Select-Object -Last 1))" }
foreach ($name in @($found.unmatched)) { if ($name) { Report WARN 'containers' "$name carries neither site's hash; not copied" } }
$pairs = @($found.pairs)
if (-not $pairs.Count) { Report OK 'copy' 'the pulled SystemInfo rows name no containers; nothing to copy'; Complete }

& (Join-Path $PSScriptRoot 'cloud_storage_copy.ps1') -SourceEnv $SourceEnv -Container ($pairs | ForEach-Object { $_.cloud }) -LocalContainer ($pairs | ForEach-Object { $_.local }) -Xperiflow $Xperiflow -Map $Map
if ($LASTEXITCODE -ne 0) { Stop 'copy' 'the databases are pulled but the storage copy failed (above); fix it and rerun with --skip-import' }
Complete
