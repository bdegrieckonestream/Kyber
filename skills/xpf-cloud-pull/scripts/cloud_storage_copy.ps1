<#
.SYNOPSIS
  Copy containers from a QA environment's cloud storage account with azcopy. The SAS comes from CLOUD_STORAGE_SAS_<ENV>
  when it is set, else from the secret CLOUD-STORAGE-SAS-<ENV> in kvaisqa2 (read under the az login, or the service
  principal from the AZURE_* variables, signed out after); with neither, azcopy uses the signed-in az identity
  (its AZCLI OAuth login, the same fallback xperiflow's pull uses).

.DESCRIPTION
  cloud_pull.ps1 calls it with -Xperiflow after running xperiflow's pull with --skip-container-copy: each -Container
  goes to the -LocalContainer at the same position, in the local storage account of the checkout's .env
  (AZURE_STORAGE_ACCOUNT_NAME and AZURE_STORAGE_CONNECTION_STRING, its BlobEndpoint when set). The local container is
  created when missing, and the destination SAS is minted from that connection string, as xperiflow's storage step
  does. With -Destination it copies to a folder or URL instead, to inspect a project's containers (on a Linux VM too).
  The cloud account is CLOUD_STORAGE_ACCOUNT_NAME from the environment or environments.json, else
  sgds<env><instance>. The QA gate of CloudPullDiscovery.psm1 applies. <ENV> is the environment upper-cased with
  '-' as '_' (aistage-ais1 -> CLOUD_STORAGE_SAS_AISTAGE_AIS1).
  Neither SAS nor the account key is printed, logged or written: they go only on azcopy's and az's command lines
  (the key through the process environment), and their output is masked before it is shown. Exits 1 on any failure,
  with the fix for the storage error.

.EXAMPLE
  & <skill>\scripts\cloud_storage_copy.ps1 -SourceEnv aistage-ais1 -Container <container> -Destination ./blobs
.EXAMPLE
  & <skill>\scripts\cloud_storage_copy.ps1 -SourceEnv aistage-ais1 -Container <cloud> -LocalContainer <local> -Xperiflow C:\src\xperiflow
#>
[CmdletBinding(DefaultParameterSetName = 'Folder')]
#Requires -Version 7
param(
  [Parameter(Mandatory)][string]$SourceEnv,
  [Parameter(Mandatory)][string[]]$Container,
  [Parameter(Mandatory, ParameterSetName = 'Folder')][string]$Destination,
  [Parameter(Mandatory, ParameterSetName = 'Local')][string]$Xperiflow,
  [Parameter(Mandatory, ParameterSetName = 'Local')][string[]]$LocalContainer,
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [switch]$DryRun
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force

$hidden = [System.Collections.Generic.List[string]]::new()
function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-16} {2}' -f $Level, $What, $Detail) }
function Stop([string]$What, [string]$Detail) { Close-Run; Report FAIL $What $Detail; exit 1 }
function Hide([string]$Text) {
  foreach ($s in $hidden) { if ($s) { $Text = $Text.Replace($s, '<SAS not shown>') } }
  $Text -replace '(?i)\bsig=[^&\s"'']+', 'sig=REDACTED' -replace '(?i)AccountKey=[^;\s"'']+', 'AccountKey=REDACTED'
}
$login = $null
$priorConn = $env:AZURE_STORAGE_CONNECTION_STRING
function Close-Run {
  if ($login -and $login.SignedInHere) { & az logout --username $env:AZURE_CLIENT_ID *> $null }
  if ($Xperiflow) { $env:AZURE_STORAGE_CONNECTION_STRING = $priorConn }
}
function Invoke-AzCopy([string]$C, [string]$From, [string]$To, [string[]]$Mode) {
  $out = & azcopy copy $From $To --recursive=true @Mode 2>&1  # pragma: allowlist secret
  $code = $LASTEXITCODE
  $out | ForEach-Object { Hide "$_" }
  if ($code -eq 0) { return }
  $text = ($out | ForEach-Object { "$_" }) -join "`n"
  if ($text -match '(AuthorizationPermissionMismatch|AuthorizationFailure|AuthenticationFailed|AuthorizationResourceTypeMismatch)') {
    $who = if ($sas) { 'the SAS' } else { 'the signed-in az identity' }
    Stop 'copy' "$account/${C}: $(Get-StorageFix $Matches[1] $account $who)"
  }
  $said = @($out | ForEach-Object { "$_".Trim() } | Where-Object { $_ -match '(?i)error|failed' }) | Select-Object -Last 1
  Stop 'copy' "$account/${C}: azcopy exited $code$(if ($said) { ": $(Hide $said)" })"
}
function Test-ContainerName([string]$Name) { $Name -match '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$' -and $Name -notmatch '--' }

# pwsh -File passes "a,b" as one string
$Container = @($Container -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($LocalContainer) { $LocalContainer = @($LocalContainer -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }

$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
if ($plan.Refusal) { Stop 'environment' $plan.Refusal }
$account = if ($plan.Values.Contains('CLOUD_STORAGE_ACCOUNT_NAME')) { $plan.Values['CLOUD_STORAGE_ACCOUNT_NAME'] } elseif ($plan.Env) { "sgds$($plan.Env)$($plan.Instance)" } else { '' }
if (-not $account) { Stop 'storage account' "can't derive $SourceEnv's storage account; set CLOUD_STORAGE_ACCOUNT_NAME" }
foreach ($c in @($Container) + @($LocalContainer | Where-Object { $_ })) {
  if (-not (Test-ContainerName $c)) { Stop 'container' "$c is not a container name (3-63 lowercase letters, digits and single hyphens)" }
}
if ($Xperiflow) {
  if (@($LocalContainer).Count -ne @($Container).Count) { Stop 'container' "-LocalContainer needs one name for each -Container ($(@($Container).Count))" }
  $envFile = Join-Path $Xperiflow '.env'
  if (-not (Test-Path $envFile)) { Stop 'local storage' "no .env at $Xperiflow; it names the local storage account the containers go to" }
  $local = @{}
  foreach ($line in Get-Content $envFile) {
    if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') { $local[$Matches[1]] = $Matches[2].Trim('"', "'") }
  }
  $localAccount = "$($local['AZURE_STORAGE_ACCOUNT_NAME'])"
  $localConn = "$($local['AZURE_STORAGE_CONNECTION_STRING'])"
  if (-not $localAccount -or -not $localConn) { Stop 'local storage' "$envFile has no AZURE_STORAGE_ACCOUNT_NAME or AZURE_STORAGE_CONNECTION_STRING" }
  if ($localConn -match '(?i)AccountKey=([^;]+)') { $hidden.Add($Matches[1]) }
  $endpoint = if ($localConn -match '(?i)(?:^|;)\s*BlobEndpoint=([^;]+)') { $Matches[1].Trim().TrimEnd('/') } else { "https://$localAccount.blob.core.windows.net" }
  if (-not $DryRun -and -not (Get-Command az -ErrorAction SilentlyContinue)) { Stop 'az' 'not on PATH; it creates the local containers and mints their SAS (winget install Microsoft.AzureCLI)' }
}
if (-not (Get-Command azcopy -ErrorAction SilentlyContinue)) { Stop 'azcopy' 'not on PATH; install azcopy (https://aka.ms/downloadazcopy)' }

$sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv
if (-not $sasInfo.Sas -and (Get-Command az -ErrorAction SilentlyContinue)) {
  $login = Connect-CloudPullAzure -OnlyIfSignedOut
  if ($login.Error) { Report WARN 'storage sas' "no $(Get-CloudStorageSasVar $SourceEnv), and kvaisqa2 can't be read: $($login.Error)" }
  else { $sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv -Vault; if ($sasInfo.Note) { Report WARN 'storage sas' $sasInfo.Note } }
}
$sas = $sasInfo.Sas
$hidden.Add($sas)
if ($sas) {
  $row = Test-CloudStorageSas -Sas $sas -Source $sasInfo.Source -Account $account -Offline
  if ($row[0] -eq 'FAIL') { Stop $row[1] $row[2] }
  $auth = "SAS from $($sasInfo.Source)"
} else {
  $auth = "the signed-in az identity (azcopy AZCLI login; set $(Get-CloudStorageSasVar $SourceEnv) or the kvaisqa2 secret $(Get-CloudStorageSasSecretName $SourceEnv) to use a SAS instead)"
  if (-not $env:AZCOPY_AUTO_LOGIN_TYPE) { $env:AZCOPY_AUTO_LOGIN_TYPE = 'AZCLI' }
}

if ($Xperiflow -and -not $DryRun) { $env:AZURE_STORAGE_CONNECTION_STRING = $localConn }
$expiry = [datetime]::UtcNow.AddHours(12).ToString('yyyy-MM-ddTHH:mmZ')
for ($i = 0; $i -lt @($Container).Count; $i++) {
  $c = @($Container)[$i]
  $src = "https://$account.blob.core.windows.net/$c" + $(if ($sas) { "?$sas" } else { '' })
  if ($Xperiflow) {
    $l = @($LocalContainer)[$i]
    Report OK 'copy' "$account/$c -> $localAccount/$l as $auth"
    if ($DryRun) { continue }
    $r = Invoke-Az storage container create --name $l --only-show-errors -o none
    if (-not $r.Ok) { Stop 'local storage' "can't create $localAccount/${l}: $(Hide (("$($r.Err) $($r.Out)".Trim() -split "`n")[0]))" }
    $r = Invoke-Az storage container generate-sas --name $l --permissions rwdlac --expiry $expiry -o tsv
    $dstSas = "$($r.Out)".Trim().Trim('"').TrimStart('?')
    if (-not $r.Ok -or -not $dstSas) { Stop 'local storage' "can't mint a SAS for $localAccount/$l from AZURE_STORAGE_CONNECTION_STRING: $(Hide (("$($r.Err) $($r.Out)".Trim() -split "`n")[0]))" }
    $hidden.Add($dstSas)
    $dst = "$endpoint/$l`?$dstSas"
  } else {
    Report OK 'copy' "$account/$c -> $(Hide $Destination) as $auth"
    if ($DryRun) { continue }
    $dst = $Destination
  }
  if ($Xperiflow -and $endpoint -like 'http://*') {
    # An emulator (Azurite) can't fetch from the cloud itself, so azcopy's service-to-service copy gets 404: stage on disk
    $stage = Join-Path ([IO.Path]::GetTempPath()) "kyber-copy-$([guid]::NewGuid().ToString('N'))"
    New-Item -ItemType Directory -Force $stage | Out-Null
    try {
      Invoke-AzCopy $c ("https://$account.blob.core.windows.net/$c/*" + $(if ($sas) { "?$sas" } else { '' })) $stage @()
      Invoke-AzCopy $c (Join-Path $stage '*') $dst @('--overwrite=ifSourceNewer', '--from-to=LocalBlob')
    } finally { Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue }
  } else {
    # --from-to: azcopy can't infer the destination's kind from a custom BlobEndpoint
    $mode = @('--overwrite=ifSourceNewer'); if ($Xperiflow) { $mode += '--from-to=BlobBlob' }
    Invoke-AzCopy $c $src $dst $mode
  }
}
Close-Run
Report OK 'done' "$(@($Container).Count) container(s) from $account"
exit 0
