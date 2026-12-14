<#
.SYNOPSIS
  Check that this machine can run os-react-rollover. Read-only: installs nothing, builds nothing, prints no secret.

.DESCRIPTION
  Prints one line per requirement: OK, WARN (some stages lose something; the line says what), or FAIL (fix it
  first; SETUP.md has a section per requirement). Exits 1 when any line is FAIL. Lumen (local OneStream on
  :9000) is assumed to be set up already and is only probed.

.EXAMPLE
  & .\.claude\skills\os-react-rollover\scripts\check_setup.ps1
#>
param(
  [string]$Synapse = 'C:\dev\repos\ai-xperiflow\synapse',
  [string]$MockDir = $(if ($env:ROLLOVER_MOCK_DIR) { $env:ROLLOVER_MOCK_DIR } else { "$env:USERPROFILE\Downloads\SensibleAI Forecast Onestack Theme vCFH" }),
  [string]$Engine = 'http://localhost:11177',
  [string]$OneStream = 'http://localhost:9000/OneStreamApp'
)
$ErrorActionPreference = 'Continue'
$script:failed = $false
function Report([string]$Level, [string]$What, [string]$Detail) {
  if ($Level -eq 'FAIL') { $script:failed = $true }
  Write-Output ('{0,-4}  {1,-24} {2}' -f $Level, $What, $Detail)
}
function Tool([string]$Name) { Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1 }

# The Lens CLI lives in ais-sdk-sensibleai (branch feature/sai-lens-v0), not in the repo that holds this skill.
$sdk = if ($env:SAI_LENS_REPO) { $env:SAI_LENS_REPO } else { 'C:\dev\repos\ai-solutions\ais-sdk-sensibleai' }
$aiSolutions = Split-Path $sdk -Parent

# Tools
if (Tool git) { Report OK 'git' (git --version) } else { Report FAIL 'git' 'not on PATH (SETUP.md: Tools)' }
if (Tool dotnet) {
  $sdks = dotnet --list-sdks 2>$null
  if ($sdks -match '^10\.') { Report OK 'dotnet' "SDK 10 present" } else { Report FAIL 'dotnet' 'no .NET 10 SDK; the Lens (sai.exe) targets net10.0 (SETUP.md: Tools)' }
} else { Report FAIL 'dotnet' 'not on PATH; install the .NET 10 SDK (SETUP.md: Tools)' }
$python = Tool python
if ($python -and $python.Source -notlike '*WindowsApps*') {
  $v = [version](([regex]::Match((& python --version 2>&1), '\d+\.\d+\.\d+')).Value)
  if ($v -ge [version]'3.10.0') { Report OK 'python' "$v" } else { Report FAIL 'python' "$v; needs 3.10 or later" }
  & python -c "import yaml" 2>$null
  if ($LASTEXITCODE -eq 0 -or (Test-Path "$env:TEMP\pyyaml-rollover\yaml")) { Report OK 'pyyaml' 'importable' } else { Report WARN 'pyyaml' 'missing; prepare_page.py installs it into %TEMP%\pyyaml-rollover on first run (needs pip and internet)' }
} else { Report FAIL 'python' 'not on PATH, or only the Microsoft Store alias (SETUP.md: Tools)' }
if (Tool rg) { Report OK 'ripgrep' 'rg on PATH' } else { Report FAIL 'ripgrep' 'rg not on PATH; the blind stages search with rg in the shell (SETUP.md: Tools)' }
if (Tool gh) {
  & gh auth status --hostname github.com *> $null
  if ($LASTEXITCODE -eq 0) { Report OK 'gh' 'logged in' } else { Report WARN 'gh' 'not logged in; Stage 8 (PR) needs `gh auth login`' }
} else { Report WARN 'gh' 'not installed; Stage 8 (PR) needs GitHub CLI' }

# The Lens CLI (ais-sdk-sensibleai, branch feature/sai-lens-v0)
$branch = git -C $sdk branch --show-current 2>$null
$lensSrc = Join-Path $sdk 'eng\src\SensibleAI.Eng.Lens'
$cliSrc = Join-Path $sdk 'eng\src\SensibleAI.Eng.Cli'
if ((Test-Path $lensSrc) -and (Test-Path $cliSrc)) { Report OK 'lens source' "$sdk on '$branch'" } else { Report FAIL 'lens source' "no eng\src\SensibleAI.Eng.Lens and SensibleAI.Eng.Cli in $sdk; clone ais-sdk-sensibleai, check out feature/sai-lens-v0, or set SAI_LENS_REPO (SETUP.md: The Lens CLI)" }
if ($env:OS_App_Path -and (Test-Path $env:OS_App_Path)) { Report OK 'OS_App_Path' $env:OS_App_Path } else { Report FAIL 'OS_App_Path' 'unset or missing; the Lens CLI build references OneStream*.dll from it (SETUP.md: The Lens CLI)' }
$saiExe = Join-Path $cliSrc 'bin\Debug\net10.0\sai.exe'
if (Test-Path $saiExe) {
  & $saiExe lens --help *> $null
  if ($LASTEXITCODE -eq 0) { Report OK 'sai lens' "$saiExe answers 'lens --help'" } else { Report FAIL 'sai lens' "$saiExe exists but 'lens --help' failed; rebuild it from feature/sai-lens-v0 (SETUP.md: The Lens CLI)" }
} else { Report WARN 'sai.exe' "not built yet at $saiExe; prepare_page.py builds it on first use, or build it by hand (SETUP.md: The Lens CLI)" }

# Input repos for the Lens
foreach ($r in 'ais-for', 'ais-frameworks', 'xperiflow-business-rules') {
  $main = Join-Path $aiSolutions $r
  $wt = Join-Path $aiSolutions "$r-worktrees\dev-lens"
  if (-not (Test-Path (Join-Path $main '.git'))) { Report FAIL $r "no clone at $main (SETUP.md: Input repos)"; continue }
  if (Test-Path $wt) {
    $dirty = git -C $wt status --porcelain 2>$null
    $at = git -C $wt rev-parse --short HEAD 2>$null
    $dev = git -C $main rev-parse --short origin/dev 2>$null
    if ($dirty) { Report WARN "$r dev-lens" "$wt is dirty; prepare builds a private store" }
    elseif ($at -ne $dev) { Report WARN "$r dev-lens" "at $at, local origin/dev is $dev; prepare --fetch, or move the worktree (SETUP.md: Input repos)" }
    else { Report OK "$r dev-lens" "$wt at origin/dev ($at)" }
  } else { Report FAIL "$r dev-lens" "missing $wt (SETUP.md: Input repos)" }
}

# Synapse and xperiflow
if (Test-Path (Join-Path $Synapse 'package.json')) {
  Report OK 'synapse checkout' $Synapse
  foreach ($f in '.npmrc', '.env') { if (Test-Path (Join-Path $Synapse $f)) { Report OK "synapse $f" 'present (not read)' } else { Report FAIL "synapse $f" "missing in $Synapse (SETUP.md: Synapse)" } }
  $xpf = Join-Path (Split-Path $Synapse -Parent) 'xperiflow'
  if (Test-Path (Join-Path $xpf '.git')) { Report OK 'xperiflow checkout' "$xpf (sibling, for npm run sync:spec)" } else { Report FAIL 'xperiflow checkout' "no clone at $xpf; Synapse's sync:spec reads ../xperiflow (SETUP.md: Synapse)" }
  & git -C $Synapse rev-parse --verify --quiet origin/ben-drew/react-rollover-brainstorm *> $null
  if ($LASTEXITCODE -eq 0) { Report OK 'design docs' 'origin/ben-drew/react-rollover-brainstorm fetched' } else { Report WARN 'design docs' 'branch ben-drew/react-rollover-brainstorm not fetched; `git -C <synapse> fetch origin ben-drew/react-rollover-brainstorm` (SETUP.md: Design docs)' }
} else { Report FAIL 'synapse checkout' "no package.json at $Synapse (SETUP.md: Synapse)" }

# Mock
if (Test-Path (Join-Path $MockDir 'SensibleAI Forecast v3 OneStack.dc.html')) { Report OK 'mock folder' $MockDir } else { Report WARN 'mock folder' "no SensibleAI Forecast v3 OneStack.dc.html in $MockDir; Stage 2 needs it for Forecast pages (SETUP.md: The mock folder)" }

# Lumen and the engine (assumed set up)
try {
  $projects = @((Invoke-RestMethod -TimeoutSec 30 "$Engine/tsf/v1/projects").data.datatable.data)
  Report OK 'xperiflow engine' "$Engine answers; $($projects.Count) projects"
} catch { Report FAIL 'xperiflow engine' "no answer from $Engine (SETUP.md: Lumen)" }
try {
  $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 20 $OneStream
  Report OK 'onestream (lumen)' "$OneStream answers"
} catch {
  if ($_.Exception.Response) { Report OK 'onestream (lumen)' "$OneStream answers ($([int]$_.Exception.Response.StatusCode))" }
  else { Report WARN 'onestream (lumen)' "no answer from $OneStream; Stage 1 live replays and Stage 7 parity need it (SETUP.md: Lumen)" }
}
if (Tool xpd) { Report OK 'xpd' 'on PATH (job caller and Docker stack helper)' } else { Report INFO 'xpd' 'not on PATH; only needed for write replays that queue a job (SETUP.md: Lumen)' }
Report INFO 'playwright MCP' 'cannot be checked from a shell; live replays and screenshots need it (SETUP.md: Cursor)'

if ($script:failed) { Write-Output ''; Write-Output 'Not ready: fix every FAIL line (SETUP.md), then run this again.'; exit 1 }
Write-Output ''; Write-Output 'Ready for os-react-rollover.'
exit 0
