<#
.SYNOPSIS
  Check that this machine can run os-test-ui. Read-only: installs nothing, starts nothing, prints no secret.

.DESCRIPTION
  Prints one line per requirement: OK, WARN (the run can go on; the line says what is lost), or FAIL (fix it
  first; SETUP.md has a section per requirement). Exits 1 when any line is FAIL.

.EXAMPLE
  & <skill folder>\scripts\check_setup.ps1
  & <skill folder>\scripts\check_setup.ps1 -Synapse D:\src\synapse -Engine http://localhost:11177 # pragma: allowlist secret
#>
param(
  [string]$Synapse,
  [string]$Engine = 'http://localhost:11177', # pragma: allowlist secret
  [string]$Repo = 'DataSenseSoftware/synapse'
)
$ErrorActionPreference = 'Continue'
if (-not $Synapse) { $Synapse = & (Join-Path $PSScriptRoot 'synapse_path.ps1') }
$script:failed = $false # pragma: allowlist secret
function Report([string]$Level, [string]$What, [string]$Detail) {
  if ($Level -eq 'FAIL') { $script:failed = $true } # pragma: allowlist secret
  Write-Output ('{0,-4}  {1,-22} {2}' -f $Level, $What, $Detail)
}
function Version([string]$Text) {
  $m = [regex]::Match($Text, '(\d+)\.(\d+)(\.(\d+))?')
  if ($m.Success) { [version]('{0}.{1}.{2}' -f $m.Groups[1].Value, $m.Groups[2].Value, $(if ($m.Groups[4].Value) { $m.Groups[4].Value } else { 0 })) }
}
function Tool([string]$Name) { Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1 }

# Tools
if (Tool git) { Report OK 'git' (git --version) } else { Report FAIL 'git' 'not on PATH (SETUP.md: Tools)' }

$onWindows = -not ((Test-Path variable:IsWindows) -and -not $IsWindows)
# stack.sh puts the newest ~/.nvm Node 24 first on PATH, so on Linux that counts even when `node` is another version.
$nvm24 = if (-not $onWindows) { Get-Item "$HOME/.nvm/versions/node/v24.*" -ErrorAction SilentlyContinue | Select-Object -Last 1 }
$nodeHint = if ($onWindows) { 'nvm-windows' } else { 'nvm install 24' }
if (Tool node) {
  $v = Version (node --version)
  if ($v.Major -eq 24) { Report OK 'node' "v$v" }
  elseif ($nvm24) { Report OK 'node' "$($nvm24.Name) under ~/.nvm (stack.sh uses it; PATH has v$v)" }
  else { Report FAIL 'node' "v$v; Synapse needs 24.x (SETUP.md: Tools, $nodeHint)" }
} else { Report FAIL 'node' "not on PATH; install Node 24.x (SETUP.md: Tools, $nodeHint)" }

if (Tool npm) { Report OK 'npm' (npm --version) } else { Report FAIL 'npm' 'not on PATH' }

$python = Tool python
if (-not $python) { $python = Tool python3 }
if ($python -and $python.Source -notlike '*WindowsApps*') {
  $v = Version (& $python.Source --version 2>&1)
  if ($v -and $v -ge [version]'3.10.0') { Report OK 'python' "$v ($($python.Source))" } else { Report FAIL 'python' "$v; needs 3.10 or later" }
} else { Report FAIL 'python' 'not on PATH, or only the Microsoft Store alias (SETUP.md: Tools)' }

if (Tool gh) {
  $v = Version ((gh --version) | Select-Object -First 1)
  if ($v -ge [version]'2.99.0') { Report OK 'gh' "$v" } else { Report WARN 'gh' "$v; reading PRs works, posting clips (step 13) needs 2.99.0 or later" }
  & gh auth status --hostname github.com *> $null
  if ($LASTEXITCODE -eq 0) {
    $name = gh repo view $Repo --json name --jq .name 2>$null
    if ($LASTEXITCODE -eq 0 -and $name) { Report OK 'gh auth' "can read $Repo" } else { Report FAIL 'gh auth' "logged in, but cannot read $Repo (SSO not authorized for the token?)" }
  } else { Report FAIL 'gh auth' 'not logged in: run `gh auth login` (SETUP.md: GitHub CLI)' }
} else { Report FAIL 'gh' 'not on PATH; install GitHub CLI 2.99.0 or later (SETUP.md: GitHub CLI)' }

# Synapse main checkout
if (Test-Path "$Synapse/package.json") {
  Report OK 'synapse checkout' $Synapse
  $pat = @('AZURE_DEV_OPS_PAT', 'XPF_PACKAGE_PAT') | Where-Object { [Environment]::GetEnvironmentVariable($_) } | Select-Object -First 1
  if (Test-Path "$Synapse/.npmrc") { Report OK 'synapse .npmrc' 'present (not read)' }
  elseif ($pat) { Report FAIL 'synapse .npmrc' "missing in $Synapse; $pat is set, so write it with scripts/write_npmrc.ps1 -Path $(Join-Path $Synapse '.npmrc') (SETUP.md: Synapse)" }
  else { Report FAIL 'synapse .npmrc' "missing in $Synapse, and neither AZURE_DEV_OPS_PAT nor XPF_PACKAGE_PAT is set; installs of @onestack/* will fail. On a cloud agent add one as a team or environment secret (runs launched from Teams get no personal secrets); otherwise az login, then npm run npmauth (SETUP.md: Synapse)" }
  if (Test-Path "$Synapse/.env") { Report OK 'synapse .env' 'present (not read)' } else { Report FAIL 'synapse .env' "missing; copy .env.example to .env in $Synapse (SETUP.md: Synapse)" }
  if (Test-Path "$Synapse/node_modules/@onestack") { Report OK 'synapse install' 'node_modules\@onestack present, so the feed worked at least once' } else { Report WARN 'synapse install' 'no node_modules\@onestack; run `npm ci` once in the checkout to prove the feed credential (SETUP.md: Synapse)' }
} else { Report FAIL 'synapse checkout' "no package.json at $Synapse; clone it there, or set OS_TEST_UI_SYNAPSE to the clone (SETUP.md: Synapse)" }

# Engine
try {
  $projects = (Invoke-RestMethod -TimeoutSec 30 "$Engine/tsf/v1/projects").data.datatable.data
  $count = @($projects).Count
  if ($count -gt 0) { Report OK 'xperiflow engine' "$Engine answers; $count projects" } else { Report WARN 'xperiflow engine' "$Engine answers but has no projects; most states will need the mock (SETUP.md: Xperiflow)" }
} catch { Report FAIL 'xperiflow engine' "no answer from $Engine/tsf/v1/projects (SETUP.md: Xperiflow)" }

if (Tool docker) {
  $names = docker ps --format '{{.Names}}' 2>$null
  if ($LASTEXITCODE -eq 0 -and ($names -contains 'xperiflow-fastapi')) { Report OK 'docker' 'xperiflow-fastapi running (engine is Docker)' }
  elseif ($LASTEXITCODE -eq 0) { Report OK 'docker' 'running; no xperiflow-fastapi, so the engine is IIS' }
  else { Report WARN 'docker' 'CLI present but the daemon does not answer; fine if the engine is IIS' }
} else { Report OK 'docker' 'not installed; fine if the engine is IIS' }

# Harness and browser
$home_ = if ($env:OS_TEST_UI_HOME) { $env:OS_TEST_UI_HOME } else { Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'os-test-ui' }
$preflight = & (Join-Path $PSScriptRoot 'find_preflight.ps1')
$found = $LASTEXITCODE -eq 0
if (-not $found) { Report FAIL 'playwright preflight' (($preflight -replace '^FAIL\s+playwright preflight\s+', '') + ' (SETUP.md: Tools)') }
if (-not (Test-Path "$home_\harness\package.json")) { Report WARN 'playwright harness' "not installed yet; SKILL step 2's preflight installs it (about 2 min, 118 MB Chromium)" }
elseif (-not $found) { Report WARN 'playwright harness' 'not checked without the Kyber preflight' }
else {
  $out = & $preflight -Dir "$home_\harness" -Check
  if ($LASTEXITCODE -eq 0) { Report OK 'playwright harness' "$home_\harness, Chromium starts" }
  else { Report WARN 'playwright harness' "$((@($out) -match '^FAIL' | Select-Object -First 1) -replace '^FAIL\s+', ''); SKILL step 2's preflight installs it" }
}

$netTcp = Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue
$listeners = if (-not $netTcp) { [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() }
foreach ($port in 3310, 3311, 3299, 3298) {
  if ($netTcp) {
    $l = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($l) { Report WARN "port $port" "in use by PID $($l.OwningProcess); the run will pick other ports" }
  } elseif (@($listeners | Where-Object Port -eq $port).Count) { Report WARN "port $port" 'in use; the run will pick other ports' }
}

Report INFO 'playwright MCP' 'cannot be checked from a shell; the agent confirms it sees user-playwright or plugin-playwright-playwright (SETUP.md: Cursor)'
Report INFO 'atlassian MCP' 'optional; without it the run has no Jira quotes and those claims are inferred'

if ($script:failed) { Write-Output ''; Write-Output 'Not ready: fix every FAIL line (SETUP.md), then run this again.'; exit 1 }
Write-Output ''; Write-Output 'Ready for os-test-ui.'
exit 0
