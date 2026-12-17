<#
.SYNOPSIS
  Write .env.cloud.<env> for xperiflow's cloud pull from Kyber's environments map and Key Vault, and remove it after.

.DESCRIPTION
  write   Looks up -SourceEnv in ..\environments.json (stops on a missing, unfinished or non-QA entry), signs in
          to Azure (a service principal from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID when all
          three are set, else the az login already in place), reads the entry's secrets from its vault with
          `az keyvault secret show` (read-only), and writes <xperiflow>\.env.cloud.<env> with the map's values.
          It refuses to overwrite a .env.cloud.<env> that it did not write.
  remove  Deletes the file if this script wrote it, and signs the service principal out if it signed it in.
  Prints key names only, never a value. Exits 1 on any failure, with the reason and the fix.

.EXAMPLE
  & <skill>\scripts\cloud_pull_secrets.ps1 write  -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
  & <skill>\scripts\cloud_pull_secrets.ps1 remove -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
#>
param(
  [Parameter(Mandatory = $true, Position = 0)][ValidateSet('write', 'remove')][string]$Action, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$Xperiflow, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$SourceEnv, # pragma: allowlist secret
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json')
)
$ErrorActionPreference = 'Continue'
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
if (-not (Test-Path $Map)) { Stop 'environments map' "no $Map" }
$entry = (Get-Content $Map -Raw | ConvertFrom-Json).environments.$SourceEnv
if (-not $entry) { Stop 'environment' "$SourceEnv has no entry in $Map. Ask the user which environment the ticket means; an admin adds new ones (README.md, Adding an environment)" }
if ($entry.kind -ne 'qa') { Stop 'environment' "$SourceEnv is not marked kind: qa in $Map. Kyber pulls only from QA environments; ask the user" } # pragma: allowlist secret
$values = [ordered]@{}
foreach ($p in $entry.values.PSObject.Properties) { $values[$p.Name] = $p.Value }
$unset = @($values.Keys | Where-Object { -not $values[$_] })
if (-not $entry.vault -or -not $entry.secrets -or $unset) {
  $what = if ($unset) { "unset: $($unset -join ', ')" } else { 'no vault or secret names' }
  Stop 'environment' "$SourceEnv's entry is unfinished ($what). $($entry.todo) Ask the user, or an admin to finish it (README.md)"
}
if ((Test-Path $target) -and -not (WrittenByUs $target)) { Stop '.env.cloud' "$target already exists and was not written by Kyber; use it as it is, or move it aside and run this again" }

if (-not (Get-Command az -ErrorAction SilentlyContinue)) { Stop 'az' 'not on PATH; install the Azure CLI' }
if ($env:AZURE_CLIENT_ID -and $env:AZURE_CLIENT_SECRET -and $env:AZURE_TENANT_ID) {
  $out = & az login --service-principal --username $env:AZURE_CLIENT_ID --password $env:AZURE_CLIENT_SECRET --tenant $env:AZURE_TENANT_ID --allow-no-subscriptions --output none 2>&1
  if ($LASTEXITCODE -ne 0) { Stop 'az login' "the service principal AZURE_CLIENT_ID could not sign in to tenant AZURE_TENANT_ID; check the three AZURE_* secrets (az said: $((@($out) | Select-Object -First 1) -replace [regex]::Escape($env:AZURE_CLIENT_SECRET), '***'))" }
  Set-Content -Path $spMarker -Value $env:AZURE_CLIENT_ID
  $principal = "service principal $env:AZURE_CLIENT_ID"
} else {
  $principal = & az account show --query user.name -o tsv 2>$null
  if (-not $principal) { Stop 'az login' 'not signed in, and AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID are not all set. Run az login, or set the service principal secrets' }
}
Report OK 'az login' $principal

$secretValues = @{}
foreach ($p in $entry.secrets.PSObject.Properties) {
  $out = & az keyvault secret show --vault-name $entry.vault --name $p.Value --query value -o tsv 2>&1
  if ($LASTEXITCODE -ne 0) {
    $err = "$out"
    if ($err -match '(?i)forbidden|403|not authorized|does not have secrets get permission|AuthorizationFailed') {
      Stop 'key vault' "403 reading $($p.Value) from $($entry.vault): $principal has no read access. Ask an admin for the Key Vault Secrets User role on $($entry.vault) for $principal (README.md, Access)"
    } elseif ($err -match '(?i)SecretNotFound') {
      Stop 'key vault' "$($entry.vault) has no secret $($p.Value); fix the secret name in $Map or ask an admin"
    } elseif ($err -match '(?i)VaultNotFound|could not be found|getaddrinfo|name or service not known|resolve') {
      Stop 'key vault' "cannot reach vault $($entry.vault) (wrong name in $Map, or no network)"
    } else { Stop 'key vault' "az keyvault secret show failed for $($p.Value) in $($entry.vault)" }
  }
  $secretValues[$p.Name] = "$out".Trim()
}
Report OK 'key vault' "read $(@($secretValues.Keys) -join ', ') from $($entry.vault) (values not shown)"

$lines = @($marker)
foreach ($k in $values.Keys) { $lines += "$k=$($values[$k])" }
foreach ($k in $secretValues.Keys) { $lines += "$k=$($secretValues[$k])" }
Set-Content -Path $target -Value $lines -Encoding ascii
if ($env:OS -eq 'Windows_NT') { & icacls $target /inheritance:r /grant:r "$($env:USERNAME):(R,W,D)" *> $null } else { & chmod 600 $target }
Report OK '.env.cloud' "wrote $target ($($values.Count + $secretValues.Count) keys); run remove after the pull"
exit 0
