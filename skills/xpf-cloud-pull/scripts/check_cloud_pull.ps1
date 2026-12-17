<#
.SYNOPSIS
  Check that this machine can run xperiflow's cloud pull from one environment. Read-only: changes nothing in
  Azure, SQL or the checkout, and prints no secret value (only key names, never .env values).

.DESCRIPTION
  One line per prerequisite from the Confluence how-to "(XPF) How-to: Use xpf-cloud-pull skill":
  OK, WARN (the pull can go on; the line says the risk), FAIL (fix it first; the line gives the fix and the
  how-to section), ASK (only the user can answer), or SKIP. Exits 1 when any line is FAIL.
  -Offline skips the Azure, network and SQL checks (for a first look, or with no az login yet).
  -Map is Kyber's environments map (default ..\environments.json): whether the environment is QA, its non-secret
  values, and the vault and secret names cloud_pull_secrets.ps1 reads. Online, it signs in a service principal
  from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID when no az login is in place, and tells
  "already has read access" apart from a 403 that needs an admin.

.EXAMPLE
  & <kyber skills>\xpf-cloud-pull\scripts\check_cloud_pull.ps1 -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
#>
param(
  [Parameter(Mandatory = $true)][string]$Xperiflow, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$SourceEnv, # pragma: allowlist secret
  [switch]$Offline,
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json')
)
$ErrorActionPreference = 'Continue'
$howTo = 'https://datasensesoftware.atlassian.net/wiki/spaces/AIENG/pages/2908880901/XPF+How-to+Use+xpf-cloud-pull+skill'
$script:failed = $false # pragma: allowlist secret
function Report([string]$Level, [string]$What, [string]$Detail) {
  if ($Level -eq 'FAIL') { $script:failed = $true } # pragma: allowlist secret
  Write-Output ('{0,-4}  {1,-24} {2}' -f $Level, $What, $Detail)
}
function Tool([string]$Name) { Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1 }
function ReadEnv([string]$Path) {
  $values = @{}
  foreach ($line in Get-Content $Path) {
    if ($line -match '^\s*(#|$)') { continue }
    if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') { $values[$Matches[1]] = $Matches[2].Trim('"', "'") }
  }
  $values
}
function Unset([hashtable]$Values, [string]$Key) { -not $Values.ContainsKey($Key) -or -not $Values[$Key] -or $Values[$Key] -match '^<.*>$' }

# Machine
if ($env:OS -eq 'Windows_NT') { Report OK 'windows' 'the pull needs sqlpackage.exe, Windows authentication and Windows services' }
else { Report FAIL 'windows' 'the pull runs on Windows only (sqlpackage.exe, Trusted_Connection, Windows services); on a Linux VM use os-bug-repro''s sim tier' }

# Checkout
if (-not (Test-Path (Join-Path $Xperiflow 'environment/cloud_sync'))) {
  Report FAIL 'xperiflow checkout' "no environment/cloud_sync under $Xperiflow; give the path of an xperiflow checkout on a branch that has the pull"
  Write-Output ''; Write-Output "How-to: $howTo"; exit 1
}
Report OK 'xperiflow checkout' $Xperiflow
if (Test-Path (Join-Path $Xperiflow '.claude/skills/xpf-cloud-pull/SKILL.md')) { Report OK 'xperiflow skill' '.claude/skills/xpf-cloud-pull/SKILL.md (follow it for the pull)' }
else { Report WARN 'xperiflow skill' 'no .claude/skills/xpf-cloud-pull/SKILL.md on this branch; follow the how-to page instead, not memory' }
$pitfalls = Join-Path $Xperiflow 'docs/worklog/2026-10-22-restore-db-skill/pitfalls.md'
if (Test-Path $pitfalls) { Report OK 'known pitfalls' "$pitfalls (check it before diagnosing a failure)" }

$versionFile = Join-Path $Xperiflow 'xperiflow/config/xperiflow_version_configuration.json'
if (Test-Path $versionFile) {
  $codeVersion = (Get-Content $versionFile -Raw | ConvertFrom-Json).framework_database_version
  Report OK 'code framework version' "$codeVersion; the skill's version check compares it with the cloud framework's SystemInfo.DatabaseVersion and pulls only on MATCH (how-to: Check versions before you pull)"
} else { Report WARN 'code framework version' "no $versionFile; the version check can't run (how-to: Check versions before you pull)" }

# Tools
$sqlpackage = Get-ChildItem -Path (Join-Path $Xperiflow 'bin') -Recurse -Filter 'sqlpackage*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($sqlpackage) {
  $v = [version]($sqlpackage.VersionInfo.FileVersion -replace '[^\d.].*$', '')
  if ($v -ge [version]'170.3.93.6') { Report OK 'sqlpackage' "$v in bin\" }
  else { Report FAIL 'sqlpackage' "$v in bin\ fails on Import; put 170.3.93.6 or later from https://aka.ms/sqlpackage-windows in bin\ (how-to: Steps, [preflight])" }
} else { Report FAIL 'sqlpackage' 'none in bin\; the auto-download fetches 170.0.94.3, which fails on Import. Put 170.3.93.6 or later from https://aka.ms/sqlpackage-windows in bin\ first (how-to: Steps, [preflight])' }
if (Tool az) { Report OK 'az' 'Azure CLI on PATH' } else { Report FAIL 'az' 'not on PATH; install the Azure CLI (winget install Microsoft.AzureCLI), then az login' }
if (Tool azcopy) { Report OK 'azcopy' 'on PATH' } else { Report WARN 'azcopy' 'not on PATH; [storage-copy] uses azcopy (or --copy-via-caller-vm); the how-to does not say whether the pull fetches it' }
if (Tool sqlcmd) { Report OK 'sqlcmd' 'on PATH (version and stamp queries)' } else { Report WARN 'sqlcmd' 'not on PATH; the how-to''s version, stamp and FKUseCaseID checks use it (or run them in SSMS)' }

# .env (local) and .env.cloud.<env>
$envFile = Join-Path $Xperiflow '.env'
$sqlServer = ''
if (Test-Path $envFile) {
  $local = ReadEnv $envFile
  if (Unset $local 'FRAMEWORK_DATABASE_RESOURCE') { Report FAIL '.env' 'no FRAMEWORK_DATABASE_RESOURCE; it names the local SQL Server the pull imports into and points projects at' }
  else { $sqlServer = $local['FRAMEWORK_DATABASE_RESOURCE']; Report OK '.env' 'FRAMEWORK_DATABASE_RESOURCE set (value not shown)' }
} else { Report FAIL '.env' "no .env at $Xperiflow; the pull reads the local settings from it" }

$cloudFile = Join-Path $Xperiflow ".env.cloud.$SourceEnv"
$cloud = @{}
$required = 'CLOUD_SQL_SERVER', 'CLOUD_FRAMEWORK_DATABASE_SCHEMA', 'CLOUD_DATASOURCES_DATABASE_SCHEMA', 'CLOUD_SITE_NAME', 'CLOUD_SQL_USER', 'CLOUD_SQL_PASSWORD', 'CLOUD_STORAGE_ACCOUNT_NAME', 'CLOUD_AZURE_RESOURCE_GROUP', 'CLOUD_AZURE_SUBSCRIPTION_ID'
$mapFile = $Map
$entry = if (Test-Path $mapFile) { (Get-Content $mapFile -Raw | ConvertFrom-Json).environments.$SourceEnv } else { $null }
$mapReady = $false # pragma: allowlist secret
$mapGap = ''
$planned = @{}
$vaultKeys = @()
$sources = ''
if (-not $entry) { Report ASK 'environment' "$SourceEnv has no entry in environments.json, so Kyber can't confirm it is a QA environment or read its secrets from Key Vault. Ask the user; an admin adds it (README.md, Adding an environment)" }
elseif ($entry.kind -ne 'qa') { Report FAIL 'environment' "$SourceEnv is not marked kind: qa in environments.json; Kyber pulls only from QA environments. Ask the user" } # pragma: allowlist secret
else {
  $fromEnv = @()
  foreach ($k in $required) {
    $v = [Environment]::GetEnvironmentVariable($k)
    if ($v) { $planned[$k] = $v; $fromEnv += $k } elseif ($entry.values.$k) { $planned[$k] = $entry.values.$k }
  }
  $vaultKeys = @($entry.secrets.PSObject.Properties | Where-Object { -not $planned.ContainsKey($_.Name) -and $_.Value })
  $gap = @($required | Where-Object { -not $planned.ContainsKey($_) -and ($vaultKeys.Name -notcontains $_ -or -not $entry.vault) })
  $sources = "from this machine's environment: $(if ($fromEnv) { $fromEnv -join ', ' } else { 'none' })$(if ($vaultKeys) { "; from vault $($entry.vault): $($vaultKeys.Name -join ', ')" })"
  if ($fromEnv -contains 'CLOUD_SQL_SERVER' -and $entry.values.CLOUD_SQL_SERVER -and $planned['CLOUD_SQL_SERVER'] -ne $entry.values.CLOUD_SQL_SERVER) {
    $mapGap = 'CLOUD_SQL_SERVER in the environment is another server'
    Report FAIL 'environment' "CLOUD_SQL_SERVER in this machine's environment is not $SourceEnv's server in environments.json, so its CLOUD_* variables are for another environment. Run in the Cursor environment for $SourceEnv, or ask the user"
  } elseif ($gap) {
    $mapGap = "no value for: $($gap -join ', ')"
    Report WARN 'environment' "QA, but $mapGap in this machine's environment or in environments.json. $($entry.todo) Set them as secrets in the Cursor environment for $SourceEnv (README.md, One Cursor environment per QA environment)"
  } else { $mapReady = $true; Report OK 'environment' "QA; $sources" } # pragma: allowlist secret
}
$writer = 'cloud_pull_secrets.ps1 write'
if (Test-Path $cloudFile) {
  $cloud = ReadEnv $cloudFile
  if ((Get-Content $cloudFile -TotalCount 1) -like '# Written by Kyber*') { Report WARN ".env.cloud.$SourceEnv" "left from an earlier Kyber pull; run cloud_pull_secrets.ps1 remove when this pull is done" }
  $missing = @($required | Where-Object { Unset $cloud $_ })
  if ($missing -and $mapReady) { Report FAIL ".env.cloud.$SourceEnv" "missing or placeholder: $($missing -join ', '). Move the file aside and let $writer create it ($sources)" }
  elseif ($missing) { Report FAIL ".env.cloud.$SourceEnv" "missing or placeholder: $($missing -join ', '); fill them from the template (how-to: How to invoke), or ask the user. Never paste a password into chat" }
  else { Report OK ".env.cloud.$SourceEnv" "all $($required.Count) keys set (values not shown)" }
} elseif ($mapReady) {
  $cloud = $planned
  Report OK ".env.cloud.$SourceEnv" "not present; $writer creates it before the pull ($sources; the rest from environments.json), and remove deletes it after"
} elseif ($entry -and $entry.kind -eq 'qa') { # pragma: allowlist secret
  Report FAIL ".env.cloud.$SourceEnv" "missing, and $writer can't write it ($mapGap). Set the missing CLOUD_* keys as Cursor environment secrets, ask the user, or ask an admin to finish the entry (README.md)"
} else {
  Report FAIL ".env.cloud.$SourceEnv" "missing at $Xperiflow (gitignored), and environments.json has no entry to write it from. Create it from the template in the how-to's How to invoke section"
}
if ($cloud['CLOUD_SITE_NAME'] -match '-([A-Za-z]+\d+)$' -and $Matches[1] -cne $Matches[1].ToUpper()) {
  Report FAIL 'CLOUD_SITE_NAME' "ends in lowercase -$($Matches[1]); it is case-sensitive (for example aisqa2.onestreamtest.com-AIS2) and a wrong case makes the container rewrites miss silently (how-to: Before you start)"
}
$expected = 'sgds' + ($SourceEnv.ToLower() -replace '[^a-z0-9]', '')
if (-not (Unset $cloud 'CLOUD_STORAGE_ACCOUNT_NAME') -and $cloud['CLOUD_STORAGE_ACCOUNT_NAME'] -ne $expected) {
  Report WARN 'CLOUD_STORAGE_ACCOUNT_NAME' "is not $expected; the how-to says the name follows sgds<env><instance> and that the README template's sg<env>ais1 is wrong"
}

# Disk
$drive = (Get-Item $Xperiflow).PSDrive
if ($drive -and $drive.Free) {
  $gb = [math]::Round($drive.Free / 1GB)
  if ($gb -lt 40) { Report WARN 'disk' "$gb GB free on $($drive.Name):; project 41 alone copied 26 GB of blobs, plus bacpacs, .bak archives and about 1 GB of azcopy logs (how-to: Before you start)" }
  else { Report OK 'disk' "$gb GB free on $($drive.Name):" }
}

# Azure, network, SQL
if ($Offline) {
  Report SKIP 'azure, network, sql' '-Offline: run again without it before the pull'
} else {
  $signedInHere = $false # pragma: allowlist secret
  $user = if (Tool az) { & az account show --query user.name -o tsv 2>$null } else { '' }
  if (-not $user -and (Tool az) -and $env:AZURE_CLIENT_ID -and $env:AZURE_CLIENT_SECRET -and $env:AZURE_TENANT_ID) {
    & az login --service-principal --username $env:AZURE_CLIENT_ID --password $env:AZURE_CLIENT_SECRET --tenant $env:AZURE_TENANT_ID --allow-no-subscriptions --output none *> $null
    if ($LASTEXITCODE -eq 0) { $user = $env:AZURE_CLIENT_ID; $signedInHere = $true } # pragma: allowlist secret
    else { Report FAIL 'az login' 'the service principal in AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID could not sign in; check those secrets' }
  }
  if (-not $user) { Report FAIL 'az login' 'not signed in: run az login, or set AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID for a service principal (how-to: Before you start)' }
  else {
    Report OK 'az login' "signed in as $user"
    $sub = $cloud['CLOUD_AZURE_SUBSCRIPTION_ID']; $rg = $cloud['CLOUD_AZURE_RESOURCE_GROUP']; $account = $cloud['CLOUD_STORAGE_ACCOUNT_NAME']
    if ($entry -and $entry.vault -and $vaultKeys) {
      foreach ($p in $vaultKeys) {
        $out = & az keyvault secret show --vault-name $entry.vault --name $p.Value --query id -o tsv 2>&1
        if ($LASTEXITCODE -eq 0) { Report OK "key vault $($entry.vault)" "$user already has read access to $($p.Value) (value not shown); no admin action needed" }
        elseif ("$out" -match '(?i)forbidden|403|not authorized|does not have secrets get permission|AuthorizationFailed') { Report FAIL "key vault $($entry.vault)" "403 on $($p.Value): ask an admin for the Key Vault Secrets User role on $($entry.vault) for $user (README.md, Access)" }
        elseif ("$out" -match '(?i)SecretNotFound') { Report FAIL "key vault $($entry.vault)" "no secret $($p.Value); fix its name in environments.json or ask an admin" }
        else { Report FAIL "key vault $($entry.vault)" "cannot reach the vault (wrong name in environments.json, or no network)" }
      }
    }
    if ($sub -and $rg) {
      & az group show --name $rg --subscription $sub --query name -o tsv *> $null
      if ($LASTEXITCODE -eq 0) { Report OK 'resource group' "can read $rg" }
      else { Report FAIL 'resource group' "cannot read $rg in subscription $sub; the firewall and storage rules in [preflight] need rights there. Ask the environment owner; never grant yourself access" }
    }
    if ($sub -and $rg -and $account) {
      $keys = & az storage account keys list --account-name $account --resource-group $rg --subscription $sub --query 'length(@)' -o tsv 2>$null
      if ($keys) { Report OK 'storage access' "can list $account's keys, so SAS tokens can be minted (keys not shown)" }
      else {
        $roles = & az role assignment list --assignee $user --include-inherited --scope "/subscriptions/$sub/resourceGroups/$rg/providers/Microsoft.Storage/storageAccounts/$account" --query '[].roleDefinitionName' -o tsv 2>$null
        if ($roles -match 'Storage Blob Data (Reader|Contributor|Owner)') { Report OK 'storage access' "Storage Blob Data role on $account" }
        else { Report FAIL 'storage access' "cannot list $account's keys and no Storage Blob Data Reader on it; ask for that role, or pull with --copy-via-caller-vm (how-to: Before you start)" }
      }
    }
  }
  $ip = try { (Invoke-RestMethod -TimeoutSec 10 'https://api.ipify.org').ToString().Trim() } catch { '' }
  if (-not $ip) { Report FAIL 'network' 'cannot reach the internet to find this machine''s public IP; the pull needs Azure SQL and Storage' }
  else {
    $server = if ($cloud['CLOUD_SQL_SERVER']) { $cloud['CLOUD_SQL_SERVER'] } else { "<CLOUD_SQL_SERVER>" }
    Report ASK 'firewall' "[preflight] adds rule dev-pull-$env:USERNAME for $ip on $server and $ip to the storage account's network rules; [teardown] removes them. Ask the user before the pull, and say so if a run stops before teardown"
  }
  if ($sqlServer -and (Tool sqlcmd)) {
    & sqlcmd -S $sqlServer -E -l 5 -b -Q 'SELECT 1' *> $null
    if ($LASTEXITCODE -eq 0) { Report OK 'local sql' 'answers with Windows authentication' }
    else { Report FAIL 'local sql' 'FRAMEWORK_DATABASE_RESOURCE does not answer with Windows authentication (sqlcmd -E); start SQL Server or fix the .env value' }
  }
}

if ($signedInHere) { & az logout --username $env:AZURE_CLIENT_ID *> $null }
Report ASK 'projects' 'each --project-ids value needs a FOR_<id> database on the cloud (on aisqa2-ais2, 44, 59, 69, 80 and 91 have none); the skill resolves them in [resolve-projects]'
Report ASK 'local data' 'the pull replaces the local framework and datasources DBs (backed up) and mixes cloud blobs into local containers (not backed up). Confirm the user has saved local work (how-to: Pitfalls)'
Write-Output ''
Write-Output "How-to: $howTo"
if ($script:failed) { Write-Output 'Not ready for the cloud pull: fix every FAIL line, then run this again.'; exit 1 }
Write-Output 'Ready for the cloud pull once every ASK line is answered.'
exit 0
