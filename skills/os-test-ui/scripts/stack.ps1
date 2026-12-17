<#
.SYNOPSIS
  Start or stop one Synapse dev server (the PR build or the base build) for an os-test-ui run.

.DESCRIPTION
  up:   refuses a port that is already in use; copies .env from the main checkout if the worktree has none;
        writes .env.local (dev auth over plain HTTP on the given port); points the application's local mapping
        at -Backend; starts `npx next dev -p <port>` hidden, logging to <run>\stack\<name>.log; waits for
        /api/health. Records the process id in <run>\stack\<name>.json.
  down: kills that process tree only and restores the mapping file with git, so the worktree is clean again.
  It never touches any other server, and never the main checkout except to read its .env.

.EXAMPLE
  .\stack.ps1 up -Name pr -Worktree C:\dev\repos\ai-xperiflow\synapse-worktrees\me\pr-107 -Port 3310 -Run $run
  .\stack.ps1 down -Name pr -Run $run
#>
param(
  [Parameter(Mandatory)][ValidateSet('up', 'down')][string]$Action,
  [Parameter(Mandatory)][string]$Name,
  [Parameter(Mandatory)][string]$Run,
  [string]$Worktree,
  [int]$Port,
  [string]$Backend = 'http://127.0.0.1:11177',
  [string]$Application = 'OneStream_AISDevelopment_v930', # pragma: allowlist secret
  [string]$MainCheckout = $(if ($env:OS_TEST_UI_SYNAPSE) { $env:OS_TEST_UI_SYNAPSE } else { 'C:\dev\repos\ai-xperiflow\synapse' }),
  [int]$TimeoutSeconds = 300
)
$ErrorActionPreference = 'Stop'
$stackDir = Join-Path $Run 'stack'
New-Item -ItemType Directory -Force $stackDir | Out-Null
$record = Join-Path $stackDir "$Name.json"
$mapping = 'dev-fixtures\application-backend-mapping.json'

if ($Action -eq 'down') {
  if (-not (Test-Path $record)) { Write-Output "${Name}: not running (no $record)"; exit 0 }
  $info = Get-Content $record -Raw | ConvertFrom-Json
  # Through cmd so a "could not be terminated" on stderr does not stop the script before the mapping is restored.
  & cmd.exe /c "taskkill /PID $($info.pid) /T /F >nul 2>&1"
  # The recorded cmd.exe can exit before its node child. Stop a listener left on the port only if it runs from this worktree.
  $listener = Get-NetTCPConnection -State Listen -LocalPort $info.port -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($listener) {
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    if ($owner.CommandLine -like "*$($info.worktree)*") { & cmd.exe /c "taskkill /PID $($listener.OwningProcess) /T /F >nul 2>&1" }
  }
  & git -C $info.worktree checkout -- $mapping 2>&1 | Out-Null
  Remove-Item $record
  Write-Output "${Name}: stopped PID $($info.pid) on port $($info.port); mapping restored"
  exit 0
}

if (-not $Worktree -or -not $Port) { throw 'up needs -Worktree and -Port' }
$listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) { throw "port $Port is in use by PID $($listener.OwningProcess); pick another (never stop a server you did not start)" }
if (-not (Test-Path (Join-Path $Worktree 'node_modules'))) { throw "$Worktree has no node_modules; run step 3 (npm ci) first" }

if (-not (Test-Path (Join-Path $Worktree '.env'))) {
  Copy-Item (Join-Path $MainCheckout '.env') (Join-Path $Worktree '.env')
}
@(
  'USE_DEV_AUTH=true' # pragma: allowlist secret
  "NEXTAUTH_URL=http://localhost:$Port/api/auth"
  "BACKEND_URL=$Backend"
  'DASH_BASE_URL=http://localhost:11177' # pragma: allowlist secret
  'NEXT_PUBLIC_ASSET_PREFIX='
) | Set-Content -Encoding ascii (Join-Path $Worktree '.env.local')

$mappingPath = Join-Path $Worktree $mapping
$json = Get-Content $mappingPath -Raw | ConvertFrom-Json
if ($json.mappings.PSObject.Properties.Name -contains $Application) {
  $json.mappings.$Application.backendUrl = $Backend
} else {
  $json.mappings | Add-Member -NotePropertyName $Application -NotePropertyValue ([pscustomobject]@{ backendUrl = $Backend })
}
# Windows PowerShell's `Set-Content -Encoding utf8` writes a BOM, and Synapse's JSON.parse rejects it.
[System.IO.File]::WriteAllText($mappingPath, ($json | ConvertTo-Json -Depth 5), (New-Object System.Text.UTF8Encoding $false)) # pragma: allowlist secret
# /api/health does not read the mapping, so prove Node can parse it before trusting a healthy server.
& node -e "JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'))" $mappingPath
if ($LASTEXITCODE -ne 0) { throw "$mappingPath is not valid JSON for Node" }

$log = Join-Path $stackDir "$Name.log"
$proc = Start-Process -FilePath 'cmd.exe' -ArgumentList "/c npx next dev -p $Port > `"$log`" 2>&1" `
  -WorkingDirectory $Worktree -WindowStyle Hidden -PassThru
[pscustomobject]@{ pid = $proc.Id; port = $Port; url = "http://localhost:$Port"; worktree = $Worktree; backend = $Backend } |
  ConvertTo-Json | Set-Content -Encoding utf8 $record

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
  Start-Sleep -Seconds 3
  if ($proc.HasExited) { throw "${Name}: next dev exited; last log lines:`n$((Get-Content $log -Tail 15) -join "`n")" }
  try {
    $health = Invoke-RestMethod -TimeoutSec 60 "http://localhost:$Port/api/health"
    Write-Output "${Name}: up on http://localhost:$Port (PID $($proc.Id), synapse $($health.version), backend $Backend)"
    exit 0
  } catch { }
}
throw "${Name}: no /api/health answer in $TimeoutSeconds s; last log lines:`n$((Get-Content $log -Tail 15) -join "`n")"
