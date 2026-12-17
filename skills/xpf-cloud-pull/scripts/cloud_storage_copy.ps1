<#
.SYNOPSIS
  Copy containers from a QA environment's cloud storage account with azcopy. The SAS comes from CLOUD_STORAGE_SAS_<ENV>
  when it is set, else from the secret CLOUD-STORAGE-SAS-<ENV> in kvaisqa2 (read under the az login, or the service
  principal from the AZURE_* variables, signed out after); with neither, azcopy uses the signed-in az identity
  (its AZCLI OAuth login, the same fallback xperiflow's pull uses).

.DESCRIPTION
  For blobs outside xperiflow's own storage step, which mints its own SAS and does not read CLOUD_STORAGE_SAS_<ENV>:
  inspecting a project's containers (on a Linux VM too), or the out-of-band copy for a pull run with
  --skip-container-copy. The account is CLOUD_STORAGE_ACCOUNT_NAME from the environment or environments.json, else
  sgds<env><instance>. The QA gate of CloudPullDiscovery.psm1 applies. <ENV> is the environment upper-cased with
  '-' as '_' (aistage-ais1 -> CLOUD_STORAGE_SAS_AISTAGE_AIS1).
  The SAS goes only on azcopy's command line: it is never printed, logged or written, and azcopy's output is
  masked before it is shown. Exits 1 on any failure, with the fix for the storage error.

.EXAMPLE
  & <skill>\scripts\cloud_storage_copy.ps1 -SourceEnv aistage-ais1 -Container <container> -Destination ./blobs
#>
param(
  [Parameter(Mandatory)][string]$SourceEnv,
  [Parameter(Mandatory)][string[]]$Container,
  [Parameter(Mandatory)][string]$Destination,
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [switch]$DryRun
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-16} {2}' -f $Level, $What, $Detail) }
function Stop([string]$What, [string]$Detail) { Report FAIL $What $Detail; exit 1 }
function Hide([string]$Text) {
  if ($sas) { $Text = $Text.Replace($sas, '<SAS not shown>') }
  $Text -replace '(?i)\bsig=[^&\s"'']+', 'sig=REDACTED'
}

$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
if ($plan.Refusal) { Stop 'environment' $plan.Refusal }
$account = if ($plan.Values.Contains('CLOUD_STORAGE_ACCOUNT_NAME')) { $plan.Values['CLOUD_STORAGE_ACCOUNT_NAME'] } elseif ($plan.Env) { "sgds$($plan.Env)$($plan.Instance)" } else { '' }
if (-not $account) { Stop 'storage account' "can't derive $SourceEnv's storage account; set CLOUD_STORAGE_ACCOUNT_NAME" }
if (-not (Get-Command azcopy -ErrorAction SilentlyContinue)) { Stop 'azcopy' 'not on PATH; install azcopy (https://aka.ms/downloadazcopy)' }

$sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv
$login = $null
if (-not $sasInfo.Sas -and (Get-Command az -ErrorAction SilentlyContinue)) {
  $login = Connect-CloudPullAzure -OnlyIfSignedOut
  if ($login.Error) { Report WARN 'storage sas' "no $(Get-CloudStorageSasVar $SourceEnv), and kvaisqa2 can't be read: $($login.Error)" }
  else { $sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv -Vault; if ($sasInfo.Note) { Report WARN 'storage sas' $sasInfo.Note } }
}
$sas = $sasInfo.Sas
function Close-Login { if ($login -and $login.SignedInHere) { & az logout --username $env:AZURE_CLIENT_ID *> $null } }
if ($sas) {
  $row = Test-CloudStorageSas -Sas $sas -Source $sasInfo.Source -Account $account -Offline
  if ($row[0] -eq 'FAIL') { Close-Login; Stop $row[1] $row[2] }
  $auth = "SAS from $($sasInfo.Source)"
} else {
  $auth = "the signed-in az identity (azcopy AZCLI login; set $(Get-CloudStorageSasVar $SourceEnv) or the kvaisqa2 secret $(Get-CloudStorageSasSecretName $SourceEnv) to use a SAS instead)"
  if (-not $env:AZCOPY_AUTO_LOGIN_TYPE) { $env:AZCOPY_AUTO_LOGIN_TYPE = 'AZCLI' }
}

foreach ($c in $Container) {
  if ($c -notmatch '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$' -or $c -match '--') { Close-Login; Stop 'container' "$c is not a container name (3-63 lowercase letters, digits and single hyphens)" }
  $src = "https://$account.blob.core.windows.net/$c" + $(if ($sas) { "?$sas" } else { '' })
  Report OK 'copy' "$account/$c -> $(Hide $Destination) as $auth"
  if ($DryRun) { continue }
  $out = & azcopy copy $src $Destination --recursive=true --overwrite=ifSourceNewer 2>&1  # pragma: allowlist secret
  $code = $LASTEXITCODE
  $out | ForEach-Object { Hide "$_" }
  if ($code -ne 0) {
    $text = ($out | ForEach-Object { "$_" }) -join "`n"
    $err = if ($text -match '(AuthorizationPermissionMismatch|AuthorizationFailure|AuthenticationFailed|AuthorizationResourceTypeMismatch)') { $Matches[1] } else { "azcopy exit $code" }
    $who = if ($sas) { 'the SAS' } else { 'the signed-in az identity' }
    Close-Login
    Stop 'copy' "$account/${c}: $(Get-StorageFix $err $account $who)"
  }
}
Close-Login
Report OK 'done' "$($Container.Count) container(s) from $account"
exit 0
