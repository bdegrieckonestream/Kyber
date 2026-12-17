<#
.SYNOPSIS
  Write .env.cloud.<env> for xperiflow's cloud pull from Kyber's environments map and Key Vault, and remove it after.

.DESCRIPTION
  write   Looks up -SourceEnv in ..\environments.json (stops on a missing or non-QA entry) and writes
          <xperiflow>\.env.cloud.<env> with the nine CLOUD_* keys. Each key comes from the process environment
          when set there (a Cursor environment's secrets), else from the entry's values, else, for the SQL login,
          from the entry's vault with `az keyvault secret show` (read-only). It signs in to Azure only when the
          vault is needed (a service principal from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID when
          all three are set, else the az login already in place). It stops when a key has no source, when the
          environment's CLOUD_SQL_SERVER differs from the entry's (the variables are for another environment),
          and refuses to overwrite a .env.cloud.<env> that it did not write.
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
$keys = 'CLOUD_SQL_SERVER', 'CLOUD_FRAMEWORK_DATABASE_SCHEMA', 'CLOUD_DATASOURCES_DATABASE_SCHEMA', 'CLOUD_SITE_NAME', 'CLOUD_STORAGE_ACCOUNT_NAME', 'CLOUD_AZURE_RESOURCE_GROUP', 'CLOUD_AZURE_SUBSCRIPTION_ID', 'CLOUD_SQL_USER', 'CLOUD_SQL_PASSWORD'
$values = [ordered]@{}
$fromEnv = @(); $fromMap = @()
foreach ($k in $keys) {
  $fromProcess = [Environment]::GetEnvironmentVariable($k)
  if ($fromProcess) { $values[$k] = $fromProcess; $fromEnv += $k }
  elseif ($entry.values.$k) { $values[$k] = $entry.values.$k; $fromMap += $k }
}
if ($fromEnv -contains 'CLOUD_SQL_SERVER' -and $entry.values.CLOUD_SQL_SERVER -and $values['CLOUD_SQL_SERVER'] -ne $entry.values.CLOUD_SQL_SERVER) {
  Stop 'environment' "CLOUD_SQL_SERVER in this machine's environment is not $SourceEnv's server in $Map, so its CLOUD_* variables are for another environment. Run in the Cursor environment for $SourceEnv, or ask the user"
}
$fromVault = @($entry.secrets.PSObject.Properties | Where-Object { -not $values.Contains($_.Name) -and $_.Value })
$unset = @($keys | Where-Object { -not $values.Contains($_) -and ($fromVault.Name -notcontains $_ -or -not $entry.vault) })
if ($unset) {
  Stop 'environment' "$SourceEnv has no value for $($unset -join ', ') in this machine's environment or in its entry. $($entry.todo) Set them as secrets in the Cursor environment for $SourceEnv, ask the user, or ask an admin to finish the entry (README.md)"
}
if ((Test-Path $target) -and -not (WrittenByUs $target)) { Stop '.env.cloud' "$target already exists and was not written by Kyber; use it as it is, or move it aside and run this again" }

function Names([object[]]$List) { if ($List) { $List -join ', ' } else { 'none' } }
if ($fromVault) {
  if (-not (Get-Command az -ErrorAction SilentlyContinue)) { Stop 'az' 'not on PATH; install the Azure CLI' }
  if ($env:AZURE_CLIENT_ID -and $env:AZURE_CLIENT_SECRET -and $env:AZURE_TENANT_ID) {
    $out = & az login --service-principal --username $env:AZURE_CLIENT_ID --password $env:AZURE_CLIENT_SECRET --tenant $env:AZURE_TENANT_ID --allow-no-subscriptions --output none 2>&1
    if ($LASTEXITCODE -ne 0) { Stop 'az login' "the service principal AZURE_CLIENT_ID could not sign in to tenant AZURE_TENANT_ID; check the three AZURE_* secrets (az said: $((@($out) | Select-Object -First 1) -replace [regex]::Escape($env:AZURE_CLIENT_SECRET), '***'))" }
    Set-Content -Path $spMarker -Value $env:AZURE_CLIENT_ID
    $principal = "service principal $env:AZURE_CLIENT_ID"
  } else {
    $principal = & az account show --query user.name -o tsv 2>$null
    if (-not $principal) { Stop 'az login' 'not signed in, and AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID are not all set. Run az login, set the service principal secrets, or set CLOUD_SQL_USER and CLOUD_SQL_PASSWORD in the Cursor environment' }
  }
  Report OK 'az login' $principal
  foreach ($p in $fromVault) {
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
    $values[$p.Name] = "$out".Trim()
  }
  Report OK 'key vault' "read $(Names $fromVault.Name) from $($entry.vault) (values not shown)"
}

$lines = @($marker) + @($keys | ForEach-Object { "$_=$($values[$_])" })
Set-Content -Path $target -Value $lines -Encoding ascii
if ($env:OS -eq 'Windows_NT') { & icacls $target /inheritance:r /grant:r "$($env:USERNAME):(R,W,D)" *> $null } else { & chmod 600 $target }
Report OK '.env.cloud' "wrote $target ($($keys.Count) keys; from the environment: $(Names $fromEnv); from the map: $(Names $fromMap); from the vault: $(Names $fromVault.Name)); run remove after the pull"
exit 0
