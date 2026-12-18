<#
.SYNOPSIS
  Check that this machine can run xperiflow's cloud pull from one environment. Read-only: changes nothing in
  Azure, SQL or the checkout, and prints no secret value (only key names, never .env values).

.DESCRIPTION
  One line per prerequisite from the Confluence how-to "(XPF) How-to: Use xpf-cloud-pull skill":
  OK, WARN (the pull can go on; the line says the risk), FAIL (fix it first; the line gives the fix and the
  how-to section), ASK (only the user can answer), or SKIP. Exits 1 when any line is FAIL.
  -Offline skips the Azure, network and SQL checks (for a first look, or with no az login yet).
  The CLOUD_* values are resolved the way cloud_pull_secrets.ps1 writes them (CloudPullDiscovery.psm1): the
  machine's environment, then the optional overrides in -Map (default ..\environments.json), then Azure discovery
  and Key Vault. Online, it signs in a service principal from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and
  AZURE_TENANT_ID when no az login is in place, runs the discovery, and checks read access to the SQL login's
  secrets (ids only); every denial names the role or policy an admin must grant and the command for it.

.EXAMPLE
  & <kyber skills>\xpf-cloud-pull\scripts\check_cloud_pull.ps1 -Xperiflow C:\dev\repos\ai-xperiflow\xperiflow -SourceEnv aisqa2-ais2
#>
#Requires -Version 7
param(
  [Parameter(Mandatory = $true)][string]$Xperiflow, # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$SourceEnv, # pragma: allowlist secret
  [switch]$Offline,
  [string]$Map = (Join-Path $PSScriptRoot '../environments.json'),
  [switch]$HumanLogin,
  [ValidateSet('auto', 'windows', 'linux')][string]$Platform = 'auto'
)
$ErrorActionPreference = 'Continue'
Import-Module (Join-Path $PSScriptRoot 'CloudPullDiscovery.psm1') -Force
Import-Module (Join-Path $PSScriptRoot 'CursorEgress.psm1') -Force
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
$onWindows = $env:OS -eq 'Windows_NT'
$cloudAgent = Test-CursorCloudAgent
# Off Windows, and on any cloud agent (xperiflow's Windows import adds a SQL firewall rule), Kyber imports over SQL authentication.
$kyberImport = if ($Platform -eq 'auto') { -not $onWindows -or $cloudAgent } else { $Platform -eq 'linux' }
if ($kyberImport -and $onWindows) { Report OK 'platform' "Windows$(if ($cloudAgent) { ' cloud agent' }): cloud_pull.ps1 imports over SQL authentication (linux_import.py, .env's SQL_USER; SQL Server needs mixed mode), then runs the pull with --skip-import" }
elseif ($kyberImport) { Report OK 'platform' 'Linux: cloud_pull.ps1 imports over SQL authentication with a Linux sqlpackage (linux_import.py), then runs the pull with --skip-import' }
else { Report OK 'platform' 'Windows: the pull imports with sqlpackage.exe and Windows authentication' }
$bootstraps = $kyberImport -and -not $onWindows
# On Linux cloud_pull.ps1 installs and starts what is missing, so a gap it fills is a WARN, not a FAIL.
function Gap([string]$What, [string]$Detail) {
  if ($bootstraps) { Report WARN $What "$Detail; cloud_pull.ps1 sets it up (linux_bootstrap.py prepare)" } else { Report FAIL $What $Detail }
}

# Checkout
if (-not (Test-Path (Join-Path $Xperiflow 'environment/cloud_sync'))) {
  Report FAIL 'xperiflow checkout' "no environment/cloud_sync under $Xperiflow; give the path of an xperiflow checkout on a branch that has the pull"
  Write-Output ''; Write-Output "How-to: $howTo"; exit 1
}
Report OK 'xperiflow checkout' $Xperiflow
if ($bootstraps) {
  $py3 = Tool python3
  if (-not $py3) { Report FAIL 'python3' 'not on PATH; cloud_pull.ps1 sets Linux up with linux_bootstrap.py, which needs it' }
  else {
    $out = @(& $py3.Source (Join-Path $PSScriptRoot 'linux_bootstrap.py') secrets --xperiflow $Xperiflow)
    if ($LASTEXITCODE -eq 0) { Report OK 'team secrets' ((@($out) -match '^OK' | Select-Object -First 1) -replace '^OK\s+secrets\s+', '') }
    else { Report FAIL 'team secrets' ((@($out) -match '^FAIL' | Select-Object -First 1) -replace '^FAIL\s+secrets\s+', '') }
  }
}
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
if ($kyberImport) {
  $sp = Find-KyberSqlPackage -Xperiflow $Xperiflow
  $zip = if ($onWindows) { 'https://aka.ms/sqlpackage-windows' } else { 'https://aka.ms/sqlpackage-linux' }
  if ($sp) {
    $v = "$(& $sp /version 2>$null)".Trim()
    if ($LASTEXITCODE -eq 0 -and $v) { Report OK 'sqlpackage' "$v at $sp" } else { Report FAIL 'sqlpackage' "$sp does not run (sqlpackage /version); unzip $zip again$(if (-not $onWindows) { ' and chmod +x it' })" }
  } else { Gap 'sqlpackage' "no sqlpackage (SQLPACKAGE, PATH, ~/sqlpackage$(if ($onWindows) { ' or environment/cloud_sync/bin' })); unzip $zip to ~/sqlpackage$(if (-not $onWindows) { ' and chmod +x ~/sqlpackage/sqlpackage' })" }
} else {
  # pull_from_cloud.py looks only in environment/cloud_sync/bin, and downloads an old build when it finds none there.
  $binRel = 'environment/cloud_sync/bin'
  $sqlpackage = Get-ChildItem -Path (Join-Path $Xperiflow $binRel) -Recurse -Filter 'sqlpackage*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($sqlpackage) {
    $v = [version]$null
    if (-not [version]::TryParse(("$($sqlpackage.VersionInfo.FileVersion)" -replace '[^\d.].*$', ''), [ref]$v)) { Report WARN 'sqlpackage' "$($sqlpackage.FullName) has no readable file version; it must be 170.3.93.6 or later (https://aka.ms/sqlpackage-windows)" }
    elseif ($v -ge [version]'170.3.93.6') { Report OK 'sqlpackage' "$v in $binRel" }
    else { Report FAIL 'sqlpackage' "$v in $binRel fails on Import; put 170.3.93.6 or later from https://aka.ms/sqlpackage-windows in $binRel (how-to: Steps, [preflight])" }
  } else { Report FAIL 'sqlpackage' "none in $binRel; the auto-download fetches 170.0.94.3, which fails on Import. Unzip 170.3.93.6 or later from https://aka.ms/sqlpackage-windows into $binRel/sqlpackage first (how-to: Steps, [preflight])" }
}
if (Tool az) { Report OK 'az' 'Azure CLI on PATH' } else { Gap 'az' "not on PATH; install the Azure CLI ($(if ($onWindows) { 'winget install Microsoft.AzureCLI' } else { 'https://aka.ms/InstallAzureCLIDeb' })), then az login" }
if (Tool azcopy) { Report OK 'azcopy' 'on PATH' } else { Report WARN 'azcopy' 'not on PATH; [storage-copy] uses azcopy (or --copy-via-caller-vm); the how-to does not say whether the pull fetches it' }
if (Tool sqlcmd) { Report OK 'sqlcmd' 'on PATH (version and stamp queries)' } else { Report WARN 'sqlcmd' 'not on PATH; the how-to''s version, stamp and FKUseCaseID checks use it (or run them in SSMS)' }

# .env (local)
$envFile = Join-Path $Xperiflow '.env'
$sqlServer = ''
if (Test-Path $envFile) {
  $local = ReadEnv $envFile
  if (Unset $local 'FRAMEWORK_DATABASE_RESOURCE') { Report FAIL '.env' 'no FRAMEWORK_DATABASE_RESOURCE; it names the local SQL Server the pull imports into and points projects at' }
  else { $sqlServer = $local['FRAMEWORK_DATABASE_RESOURCE']; Report OK '.env' 'FRAMEWORK_DATABASE_RESOURCE set (value not shown)' }
  $storage = "$($local['AZURE_STORAGE_CONNECTION_STRING'])"
  if ($storage -match ';\s*;|;\s*$') { Report FAIL '.env' "AZURE_STORAGE_CONNECTION_STRING has an empty part (a trailing or doubled ';', common when pasting Azurite's string); xperiflow's parser rejects it, so drop the extra ';'" }
  $shadowed = Get-ShadowedLocalSettings $envFile
  if ($shadowed.Count) { Report WARN 'local target' "the process environment sets $($shadowed.Keys -join ', ') to values other than .env's; the pull's session would prefer them, so cloud_pull.ps1 passes .env's values to the pull (values not shown)" }
} else { Gap '.env' "no .env at $Xperiflow; the pull reads the local settings from it" }

# The environment and its CLOUD_* values (QA gate, then discovery in Azure)
$cloudFile = Join-Path $Xperiflow ".env.cloud.$SourceEnv"
$required = Get-CloudPullKeys
$plan = Get-CloudPullPlan -SourceEnv $SourceEnv -Map $Map
$user = ''; $signedInHere = $false # pragma: allowlist secret
$fileOk = (Test-Path $cloudFile) -and -not @($required | Where-Object { Unset (ReadEnv $cloudFile) $_ })
$needsAzure = (Test-PlanNeedsAzure $plan) -and -not ($fileOk -and $plan.QaBy)
if (-not $Offline -and ((Tool az) -or $needsAzure)) {
  $login = Connect-CloudPullAzure -OnlyIfSignedOut -HumanLogin:$HumanLogin
  if ($login.Error) { Report FAIL 'az login' "$($login.Error) (how-to: Before you start)" }
  else { $user = $login.Assignee; $principal = $login.Principal; $signedInHere = $login.SignedInHere; Report OK 'az login' "signed in as $($login.Principal)" }
}
$planReady = $false # pragma: allowlist secret
if ($plan.Refusal) { Report FAIL 'environment' $plan.Refusal }
elseif (-not $needsAzure) { $planReady = $true; Report OK 'environment' "$($plan.QaBy); $(Get-SourceSummary $plan)" } # pragma: allowlist secret
elseif ($Offline) {
  $pending = @(Get-MissingValueKeys $plan) + @(if (Test-SecretsMissing $plan) { 'CLOUD_SQL_USER', 'CLOUD_SQL_PASSWORD' })
  $qa = if ($plan.QaBy) { $plan.QaBy } else { 'not in environments.json, so Azure must show it is QA (SiteName tag on onestreamtest.com)' }
  Report WARN 'environment' "$qa; to discover in Azure: $($pending -join ', '). Run again without -Offline"
} elseif ($user) {
  $plan = Complete-CloudPullPlan -Plan $plan -Principal $principal -Assignee $user -Probe
  foreach ($o in $plan.Oks) { Report OK $o[0] $o[1] }
  foreach ($w in $plan.Warns) { Report WARN $w[0] $w[1] }
  foreach ($f in $plan.Fails) { Report FAIL $f[0] $f[1] }
  if ($plan.Refusal) { Report FAIL 'environment' $plan.Refusal }
  elseif (-not $plan.Fails.Count) { $planReady = $true; Report OK 'environment' "$($plan.QaBy); $(Get-SourceSummary $plan)" } # pragma: allowlist secret
}

$writer = 'cloud_pull_secrets.ps1 write'
$cloud = @{}
if (Test-Path $cloudFile) {
  $cloud = ReadEnv $cloudFile
  if ((Get-Content $cloudFile -TotalCount 1) -like '# Written by Kyber*') { Report WARN ".env.cloud.$SourceEnv" "left from an earlier Kyber pull; run cloud_pull_secrets.ps1 remove when this pull is done" }
  $missing = @($required | Where-Object { Unset $cloud $_ })
  if ($missing -and $planReady) { Report FAIL ".env.cloud.$SourceEnv" "missing or placeholder: $($missing -join ', '). Move the file aside and let $writer create it ($(Get-SourceSummary $plan))" }
  elseif ($missing) { Report FAIL ".env.cloud.$SourceEnv" "missing or placeholder: $($missing -join ', '); fill them from the template (how-to: How to invoke), or ask the user. Never paste a password into chat" }
  else { Report OK ".env.cloud.$SourceEnv" "all $($required.Count) keys set (values not shown)" }
} elseif ($planReady) {
  foreach ($k in $plan.Values.Keys) { $cloud[$k] = $plan.Values[$k] }
  Report OK ".env.cloud.$SourceEnv" "not present; $writer creates it before the pull, and remove deletes it after"
} elseif ($Offline -and -not $plan.Refusal) {
  Report SKIP ".env.cloud.$SourceEnv" "not present; whether $writer can write it depends on the Azure discovery above"
} else {
  Report FAIL ".env.cloud.$SourceEnv" "missing, and $writer can't write it yet: fix the environment lines above, set the missing CLOUD_* keys as Cursor environment secrets, or ask the user"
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
$account = $cloud['CLOUD_STORAGE_ACCOUNT_NAME']
$sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv
if ($Offline) {
  if ($account -and $sasInfo.Sas) { $row = Test-CloudStorageSas -Sas $sasInfo.Sas -Source $sasInfo.Source -Account $account -Offline; Report @row }
  Report SKIP 'azure, network, sql' '-Offline: run again without it before the pull'
} else {
  $ips = @(Get-EgressIps)
  foreach ($row in (Get-CursorEgressReport -Ips $ips)) { Report @row }
  if ($account -and -not $sasInfo.Sas -and $user) { $sasInfo = Resolve-CloudStorageSas -SourceEnv $SourceEnv -Vault -IdOnly }
  if ($account -and $sasInfo.Sas -eq '<in vault>') { Report OK 'storage sas' "$($sasInfo.Source) exists and $user can read it (value not read); cloud_pull.ps1 copies the pulled containers with it" }
  elseif ($account -and $sasInfo.Sas) { $row = Test-CloudStorageSas -Sas $sasInfo.Sas -Source $sasInfo.Source -Account $account; Report @row }
  elseif ($account -and $sasInfo.Note) { Report WARN 'storage sas' "$($sasInfo.Note); without $(Get-CloudStorageSasVar $SourceEnv) or that secret, azcopy falls back to OAuth (README.md, Storage SAS)" }
  $hasSas = [bool]$sasInfo.Sas
  if ($user) {
    $sub = $cloud['CLOUD_AZURE_SUBSCRIPTION_ID']; $rg = $cloud['CLOUD_AZURE_RESOURCE_GROUP']
    if ($sub -and $rg) {
      $g = Invoke-Az group show --name $rg --subscription $sub --query name -o tsv
      if ($g.Ok) { Report OK 'resource group' "can read $rg; the [preflight] firewall and storage rules can run as $user" }
      else { Report WARN 'resource group' "cannot read $rg as $user (no management-plane role), so the [preflight] SQL firewall rule and storage network rule can't be added by this identity. Where the cloud SQL server and storage block public IPs that no rule allows yet, the pull needs a human with management rights to run those steps, or --copy-via-caller-vm for storage. Discovery and the SQL login do not need this (README.md, The pull's own Azure steps)" }
    }
    $keys = if ($sub -and $rg -and $account) { & az storage account keys list --account-name $account --resource-group $rg --subscription $sub --query 'length(@)' -o tsv 2>$null }
    if ($keys) { Report OK 'storage access' "can list $account's keys, so the pull mints its own SAS tokens (keys not shown)" }
    elseif ($account -and -not $hasSas) { $row = Test-CloudStorageOAuth $account $user; Report @row }
  }
  $ip = $ips | Select-Object -First 1
  if (-not $ip) { Report FAIL 'network' 'cannot reach the internet to find this machine''s public IP; the pull needs Azure SQL and Storage' }
  else {
    $server = if ($cloud['CLOUD_SQL_SERVER']) { $cloud['CLOUD_SQL_SERVER'] } else { "<CLOUD_SQL_SERVER>" }
    if (Test-CursorCloudAgent) { Report OK 'firewall' "a Cursor cloud agent: Kyber adds no SQL firewall or storage network rule, so $server must already allow this egress (the allowlisted anyrun blocks; restricted-egress environments use NAT IPs outside them). cloud_pull.ps1 stops instead of letting the pull add one (references/azure-access-setup.md)" }
    else { Report ASK 'firewall' "[preflight] adds rule dev-pull-$env:USERNAME for $ip on $server and $ip to the storage account's network rules; [teardown] removes them. Ask the user before the pull, and say so if a run stops before teardown" }
  }
  $sqlcmd = Tool sqlcmd; if (-not $sqlcmd -and $kyberImport -and (Test-Path '/opt/mssql-tools18/bin/sqlcmd')) { $sqlcmd = Get-Command '/opt/mssql-tools18/bin/sqlcmd' }
  if ($sqlServer -and $sqlcmd -and $kyberImport) {
    $sqlUser = "$($local['SQL_USER'])"
    $env:SQLCMDPASSWORD = "$($local['SQL_PASSWORD'])"
    $admin = "$(& $sqlcmd -S $sqlServer -U $sqlUser -C -l 5 -b -h -1 -W -Q "SET NOCOUNT ON; SELECT IS_SRVROLEMEMBER('sysadmin')" 2>$null)".Trim()
    $ok = $LASTEXITCODE -eq 0
    $major = if ($ok) { "$(& $sqlcmd -S $sqlServer -U $sqlUser -C -l 5 -b -h -1 -W -Q "SET NOCOUNT ON; SELECT SERVERPROPERTY('ProductMajorVersion')" 2>$null)".Trim() }
    Remove-Item Env:SQLCMDPASSWORD
    if (-not $ok) { Gap 'local sql' "FRAMEWORK_DATABASE_RESOURCE does not answer to .env's SQL_USER with SQL authentication; start SQL Server (xperiflow's docker/mounted-app stack) or fix .env" }
    elseif ($admin -ne '1') { Report FAIL 'local sql' ".env's SQL_USER $sqlUser is not a sysadmin; the import creates databases and remaps users (the Docker stack uses sa)" }
    else { Report OK 'local sql' "answers with SQL authentication as $sqlUser, a sysadmin" }
    if ($ok -and $major -match '^\d+$' -and [int]$major -lt 17) { Report WARN 'local sql version' "SQL Server major $major; a bacpac with a VECTOR column (aistage-ais1 FOR_13's TargetEmbeddings) imports only into SQL Server 2025 (major 17) or later, so its import fails with 'Cannot find data type VECTOR'" }
  } elseif ($sqlServer -and $sqlcmd) {
    & $sqlcmd -S $sqlServer -E -l 5 -b -Q 'SELECT 1' *> $null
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
