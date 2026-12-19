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
$home_ = if ($env:OS_TEST_UI_HOME) { $env:OS_TEST_UI_HOME } else { Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'os-test-ui' }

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
    # Without GH_TOKEN a cloud VM's gh is the Cursor GitHub App: it reads PRs, but GitHub refuses its attachment uploads.
    $login = "$(gh api user --jq .login 2>$null)".Trim()
    $cloud = if ($env:KYBER_CLOUD) { $env:KYBER_CLOUD.Trim().ToLower() -notin '0', 'false', 'no' } else { [bool](Get-ChildItem Env: | Where-Object { $_.Name -like 'CLOUD_AGENT_*' } | Select-Object -First 1) -or (Test-Path '/agent/repos' -PathType Container) }  # pragma: allowlist secret
    $why = if (-not $login -or $login -match '\[bot\]$|^cursor') { "gh is signed in as $(if ($login) { $login } else { 'a GitHub App' }), not a user" } elseif ($cloud -and -not $env:GH_TOKEN) { 'GH_TOKEN is not set on this cloud VM, so gh may fall back to the Cursor GitHub App' }
    if ($why) { Report WARN 'gh upload' "$why; it can read PRs but can't attach screenshots or clips, so step 13 publishes them from $(Join-Path $home_ 'harness/runs/<run>/evidence') to the repo's kyber-media branch with kyber_pr_media.py: images show inline, clips as GIFs with an MP4 link. For clips that play as videos, add the user's own PAT as the secret GH_TOKEN (Cursor Settings > Cloud Agents > Secrets) and start a new agent (SETUP.md: GitHub CLI)" }
    else { Report OK 'gh upload' "signed in as $login; can attach screenshots and clips (step 13)" }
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

# Engine, and whether this machine can host one
function Listening([int]$Port) {
  if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) { return [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1) }
  [bool](@([System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object Port -eq $Port).Count)
}
$dockerUp = $false  # pragma: allowlist secret
$names = @()
if (Tool docker) {
  $names = @(docker ps --format '{{.Names}}' 2>$null)
  $dockerUp = $LASTEXITCODE -eq 0
}
$engineUp = $false  # pragma: allowlist secret
try {
  $projects = (Invoke-RestMethod -TimeoutSec 30 "$Engine/tsf/v1/projects").data.datatable.data
  $engineUp = $true  # pragma: allowlist secret
  $count = @($projects).Count
  if ($count -gt 0) { Report OK 'xperiflow engine' "$Engine answers; $count projects" } else { Report WARN 'xperiflow engine' "$Engine answers but has no projects; most states will need the mock (SETUP.md: Xperiflow)" }
} catch { }
if ($engineUp) {
  if ($names -contains 'xperiflow-fastapi') { Report OK 'docker' 'xperiflow-fastapi running (engine is Docker)' }
  elseif ($dockerUp) { Report OK 'docker' 'running; no xperiflow-fastapi, so the engine is IIS' }
} else {
  $sql = @()
  if ($onWindows) {
    if (Get-Service -Name 'MSSQL*' -ErrorAction SilentlyContinue | Where-Object Name -notlike 'MSSQLFDLauncher*' | Select-Object -First 1) { $sql += 'a SQL Server service' }
  }
  if (Get-Process -Name sqlservr -ErrorAction SilentlyContinue) { $sql += 'a sqlservr process' }
  if ($names -contains 'sql-server') { $sql += 'the sql-server container' }
  foreach ($port in 1433, 14330) { if (Listening $port) { $sql += "a listener on port $port" } }
  $root = -not $onWindows -and ((& id -u 2>$null) -eq '0' -or ((Tool sudo) -and $(& sudo -n true *> $null; $LASTEXITCODE -eq 0)))  # pragma: allowlist secret
  $pull = 'Kyber xpf-cloud-pull: cloud_pull.ps1 -Platform linux installs Docker, SQL Server 2025, Azurite and the engine, pulls a project and starts the engine; it needs a feed token (UV_PUBLISH_TOKEN, AZURE_DEV_OPS_PAT or the team XPF_PACKAGE_PAT) and the service principal (AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_CLIENT_SECRET)'
  if ($dockerUp) { Report FAIL 'xperiflow engine' "no answer from $Engine/tsf/v1/projects, but Docker runs here: start xperiflow's docker/mounted-app stack, or pull a project with $pull (SETUP.md: Xperiflow)" }
  elseif ($sql.Count) { Report FAIL 'xperiflow engine' "no answer from $Engine/tsf/v1/projects; SQL Server is here ($($sql -join ', ')), so start the engine against it (SETUP.md: Xperiflow)" }
  elseif ($root) { Report FAIL 'xperiflow engine' "no answer from $Engine/tsf/v1/projects and no Docker or SQL Server yet; this Linux machine can host one: $pull (SETUP.md: Xperiflow)" }
  else {
    Report FAIL 'xperiflow engine' "no answer from $Engine/tsf/v1/projects (SETUP.md: Xperiflow)"
    $fix = if ($onWindows) { 'install Docker Desktop, or SQL Server 2025 and the IIS engine (on the Forecast React Windows VM: scripts/environments/forecast-react/setup-windows.ps1 install, as admin), or run on a Linux cloud agent with sudo' } else { 'run on a Linux machine with sudo, or install Docker here' }
    Report FAIL 'machine' "can't host the local engine: no Docker daemon and no SQL Server (service, process, or listener on 1433 or 14330)$(if (-not $onWindows) { ', and no sudo to install them' }). os-test-ui needs a real engine with data, so don't mock it: $fix. On Linux, $pull"
  }
}

# Harness and browser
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
foreach ($port in 3310, 3311, 3299, 3298) {
  if ($netTcp) {
    $l = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($l) { Report WARN "port $port" "in use by PID $($l.OwningProcess); the run will pick other ports" }
  } elseif (Listening $port) { Report WARN "port $port" 'in use; the run will pick other ports' }
}

Report INFO 'playwright MCP' 'cannot be checked from a shell; the agent confirms it sees user-playwright or plugin-playwright-playwright (SETUP.md: Cursor)'
Report INFO 'atlassian MCP' 'optional; without it the run has no Jira quotes and those claims are inferred'

if ($script:failed) { Write-Output ''; Write-Output 'Not ready: fix every FAIL line (SETUP.md), then run this again.'; exit 1 }
Write-Output ''; Write-Output 'Ready for os-test-ui.'
exit 0
