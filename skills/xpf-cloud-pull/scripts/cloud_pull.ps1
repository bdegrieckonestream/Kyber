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
  Run at the checkout's root with the pull's Python (-Python, default python). Exits 1 when the pull or the copy
  fails, after printing the step and its fix.

.EXAMPLE
  & <skill>\scripts\cloud_pull.ps1 -Xperiflow C:\src\xperiflow -SourceEnv aistage-ais1 -ProjectIds 12,15
.EXAMPLE
  & <skill>\scripts\cloud_pull.ps1 -Xperiflow C:\src\xperiflow -SourceEnv aistage-ais1 -ProjectIds 12 --skip-import
#>
param(
  [Parameter(Mandatory)][string]$Xperiflow,
  [Parameter(Mandatory)][string]$SourceEnv,
  [Parameter(Mandatory)][string[]]$ProjectIds,
  [string]$Python = 'python',
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [switch]$AllowNonWindows,
  [Parameter(ValueFromRemainingArguments)][string[]]$PullArgs
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-16} {2}' -f $Level, $What, $Detail) }
function Stop([string]$What, [string]$Detail) { Report FAIL $What $Detail; exit 1 }

if ($env:OS -ne 'Windows_NT' -and -not $AllowNonWindows) {
  Stop 'windows' 'the pull runs on Windows only: sqlpackage.exe (the Windows build), Integrated Security for the import and the post-import SQL steps, and Windows services. On a Linux VM use os-bug-repro''s live environment tier for a Synapse or frontend bug, else its sim tier'
}
if (-not (Test-Path (Join-Path $Xperiflow 'environment/cloud_sync'))) { Stop 'xperiflow' "$Xperiflow has no environment/cloud_sync; check out a branch with the cloud pull" }
if (-not (Test-Path (Join-Path $Xperiflow ".env.cloud.$SourceEnv"))) { Stop 'env file' "no .env.cloud.$SourceEnv in $Xperiflow; run cloud_pull_secrets.ps1 write first" }
$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
if ($plan.Refusal) { Stop 'environment' $plan.Refusal }

$ids = (@($ProjectIds) -join ',') -replace '\s', ''
$passed = @($PullArgs | Where-Object { $_ })
$own = @($passed | Where-Object { $_ -in '--skip-container-copy', '--copy-via-caller-vm' })
$dry = $passed -contains '--dry-run'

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
$pullCmd = @('-m', 'environment.cloud_sync.pull_from_cloud', '--source-env', $SourceEnv, '--project-ids', $ids) + $passed
if ($own) { Report OK 'mode' "pull with $($own -join ' ') as given; Kyber copies no storage" }
elseif ($kyberCopies) { $pullCmd += '--skip-container-copy'; Report OK 'mode' "pull the databases with --skip-container-copy, then copy the containers with the SAS from $($sasInfo.Source)" }
else { Report OK 'mode' "no storage SAS for $SourceEnv ($(Get-CloudStorageSasVar $SourceEnv) or kvaisqa2 $(Get-CloudStorageSasSecretName $SourceEnv)); the pull copies storage itself" }

Push-Location $Xperiflow
try { & $Python @pullCmd; $code = $LASTEXITCODE } finally { Pop-Location }
if ($code -ne 0) { Stop 'pull' "pull_from_cloud exited $code; see its output above (the how-to's Pitfalls cover most failures). Kyber copied no storage" }
Report OK 'pull' 'pull_from_cloud finished'
if (-not $kyberCopies) { exit 0 }
if ($dry) { Report OK 'copy' "dry run: after a real pull, the containers its SystemInfo rows name are copied with the SAS from $($sasInfo.Source)"; exit 0 }

$listed = & $Python (Join-Path $PSScriptRoot 'pull_containers.py') --xperiflow $Xperiflow --source-env $SourceEnv --project-ids $ids 2>&1
$text = @($listed | ForEach-Object { "$_" })
if ($LASTEXITCODE -ne 0) { Stop 'containers' "can't list the pulled containers: $(($text | Select-Object -Last 1)). Fix it, then rerun with --skip-import" }
try { $found = ($text | Select-Object -Last 1) | ConvertFrom-Json } catch { Stop 'containers' "pull_containers.py printed no container list: $(($text | Select-Object -Last 1))" }
foreach ($name in @($found.unmatched)) { if ($name) { Report WARN 'containers' "$name carries neither site's hash; not copied" } }
$pairs = @($found.pairs)
if (-not $pairs.Count) { Report OK 'copy' 'the pulled SystemInfo rows name no containers; nothing to copy'; exit 0 }

& (Join-Path $PSScriptRoot 'cloud_storage_copy.ps1') -SourceEnv $SourceEnv -Container ($pairs | ForEach-Object { $_.cloud }) -LocalContainer ($pairs | ForEach-Object { $_.local }) -Xperiflow $Xperiflow -Map $Map
if ($LASTEXITCODE -ne 0) { Stop 'copy' 'the databases are pulled but the storage copy failed (above); fix it and rerun with --skip-import' }
exit 0
