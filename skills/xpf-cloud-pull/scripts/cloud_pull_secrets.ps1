<#
.SYNOPSIS
  Write .env.cloud.<env> for xperiflow's cloud pull, with every CLOUD_* value resolved from Azure, and remove it after.

.DESCRIPTION
  write   Resolves the nine CLOUD_* keys of -SourceEnv (CloudPullDiscovery.psm1) and writes <xperiflow>\.env.cloud.<env>.
          Each key comes from the process environment when set there (a Cursor environment's secrets), else from the
          optional overrides in ..\environments.json, else from the naming conventions confirmed admin-free by DNS
          (SQL server, databases, storage account, resource group, site name; subscription from the one the
          principal can see), with Azure Resource Graph as an optional upgrade that corrects them and reads VM tags
          when the principal has Reader. The SQL login comes from Key Vault, read-only. It signs in only when Azure
          is needed (a service principal from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID when all three
          are set, else the az login already in place; -HumanLogin uses the existing az login so a human who can read
          the vault, signed in with az login --use-device-code, is used instead of the service principal). It refuses
          anything not shown to be QA (an entry not marked kind: qa, a prd instance, a SiteName off onestreamtest.com),
          stops on a key with no source naming the admin-free fix and any role that would also grant it, stops when
          the environment's CLOUD_SQL_SERVER is another environment's, and won't overwrite a file it did not write.
  remove  Deletes the file if this script wrote it, and signs the service principal out if it signed it in.
  Prints key names and their sources only, never a value. Exits 1 on any failure, with the reason and the fix.

.EXAMPLE
  & <skill>\scripts\cloud_pull_secrets.ps1 write  -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
  & <skill>\scripts\cloud_pull_secrets.ps1 remove -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
#>
#Requires -Version 7
param(
  [Parameter(Mandatory = $true, Position = 0)][ValidateSet('write', 'remove')][string]$Action, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$Xperiflow, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$SourceEnv, # pragma: allowlist secret
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [switch]$HumanLogin
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force
$marker = '# Written by Kyber xpf-cloud-pull/scripts/cloud_pull_secrets.ps1; removed after the pull. Do not edit.'
$target = Join-Path $Xperiflow ".env.cloud.$SourceEnv"
$spMarker = Join-Path $Xperiflow ".env.cloud.$SourceEnv.kyber-sp"

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-20} {2}' -f $Level, $What, $Detail) }
function Stop([string]$What, [string]$Detail) { Report FAIL $What $Detail; exit 1 }
function WrittenByUs([string]$Path) { (Test-Path $Path) -and ((Get-Content $Path -TotalCount 1) -eq $marker) }

if ($Action -eq 'remove') {
  if (WrittenByUs $target) { Remove-Item -Force $target; Report OK 'removed' $target }
  elseif (Test-Path $target) { Report OK 'kept' "$target was not written by Kyber" }
  else { Report OK 'removed' "no $target" }
  if (Test-Path $spMarker) {
    $clientId = Get-Content $spMarker -TotalCount 1
    & az logout --username $clientId *> $null
    Remove-Item -Force $spMarker
    Report OK 'az logout' 'service principal signed out'
  }
  exit 0
}

if (-not (Test-Path (Join-Path $Xperiflow 'environment/cloud_sync'))) { Stop 'xperiflow checkout' "no environment/cloud_sync under $Xperiflow" }
$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
if ($plan.Refusal) { Stop 'environment' $plan.Refusal }
if ((Test-Path $target) -and -not (WrittenByUs $target)) { Stop '.env.cloud' "$target already exists and was not written by Kyber; use it as it is, or move it aside and run this again" }

if (Test-PlanNeedsAzure $plan) {
  $login = Connect-CloudPullAzure -HumanLogin:$HumanLogin
  if ($login.Error) { Stop 'az login' "$($login.Error). Or set every CLOUD_* key in the Cursor environment for $SourceEnv" }
  if ($login.SignedInHere) { Set-Content -Path $spMarker -Value $env:AZURE_CLIENT_ID }
  Report OK 'az login' $login.Principal
  $plan = Complete-CloudPullPlan -Plan $plan -Principal $login.Principal -Assignee $login.Assignee
  if ($plan.Refusal) { Stop 'environment' $plan.Refusal }
  foreach ($w in $plan.Warns) { Report WARN $w[0] $w[1] }
  foreach ($f in $plan.Fails) { Report FAIL $f[0] $f[1] }
  if ($plan.Fails.Count) { exit 1 }
  if ($plan.Vault) { Report OK 'key vault' "read CLOUD_SQL_USER, CLOUD_SQL_PASSWORD from $($plan.Vault) (values not shown)" }
}

$keys = Get-CloudPullKeys
$unset = @($keys | Where-Object { -not $plan.Values.Contains($_) })
if ($unset) { Stop 'environment' "$SourceEnv has no value for $($unset -join ', '). Set them in the Cursor environment for $SourceEnv, or ask the user" }
$lines = @($marker) + @($keys | ForEach-Object { "$_=$($plan.Values[$_])" })
Set-Content -Path $target -Value $lines -Encoding ascii
if ($env:OS -eq 'Windows_NT') { & icacls $target /inheritance:r /grant:r "$($env:USERNAME):(R,W,D)" *> $null } else { & chmod 600 $target }
Report OK '.env.cloud' "wrote $target ($($keys.Count) keys; $(Get-SourceSummary $plan)); run remove after the pull"
exit 0
