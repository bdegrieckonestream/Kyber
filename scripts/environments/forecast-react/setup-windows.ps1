<#
.SYNOPSIS
  Set up the "Forecast React Environment" Windows cloud VM for xperiflow's cloud pull (Kyber xpf-cloud-pull),
  the Synapse dev server, Kyber synapse-live-env and os-test-ui. Idempotent and non-interactive.

.DESCRIPTION
  -Phase install  (environment.json "install"; runs at each Build, team secrets only, saved into the snapshot)
      Machine-wide, elevated through RunAs when the shell is not (installers need admin):
        PowerShell 7, Node 24 (replaces the image's Node 22 in C:\Program Files\nodejs), Azure CLI,
        ODBC Driver 18, SQL Server 2025 Developer (default instance, Windows + SQL auth, TCP 1433; an older
        default instance is upgraded in place),
        azcopy, go-sqlcmd and sqlpackage in C:\tools, Defender exclusions, the SQL login from xperiflow's
        .env.example, and write access for the SQL service to xperiflow\database_backups.
      Per user, in this (unelevated) shell because RunAs drops the injected secrets:
        sqlpackage into xperiflow\environment\cloud_sync\bin, Miniconda and the pyxperiflow env (xperiflow's
        own install_conda_env.ps1; needs PrivatePipIndex and AZURE_DEV_OPS_PAT), Synapse npm ci (a temporary
        .npmrc from AZURE_DEV_OPS_PAT or XPF_PACKAGE_PAT, deleted after), Playwright Chromium for the
        os-test-ui harness and for Synapse's own @playwright/test, straight from cdn.playwright.dev.
      Writes no secret to disk that outlives the step.
  -Phase start    (environment.json "start"; runs at each agent boot, all secrets)
      Starts SQL Server if it is stopped and writes xperiflow\.env from .env.example when it is missing
      (secrets filled from the agent's environment; never written at install, so never in the snapshot).
  -Phase check    Read-only: one OK/WARN/FAIL line per tool. Exits 1 on any FAIL.
  Windows only (Windows PowerShell 5.1 or pwsh 7); it stops at once on any other OS. A Linux environment needs
  its own setup script beside this one; nothing here is used by Kyber's skills.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\agent\repos\Kyber\scripts\environments\forecast-react\setup-windows.ps1 -Phase install
#>
param(
  [ValidateSet('install', 'start', 'check')][string]$Phase = 'install',
  [string]$Repos = 'C:\agent\repos',
  [string]$Tools = 'C:\tools',
  [int]$SqlMaxMemoryMb = 16384,
  [string]$SqlIsoUrl = 'https://download.microsoft.com/download/dea8c210-c44a-4a9d-9d80-0c81578860c5/ENU/SQLServer2025-x64-ENU-EntDev.iso',
  [switch]$SkipSqlServer,
  [switch]$SkipPython,
  [switch]$SkipSynapse,
  [switch]$SkipPlaywright,
  [switch]$AdminStep,
  [string]$LogFile = ''
)
if ($env:OS -ne 'Windows_NT') { Write-Output 'FAIL  platform               setup-windows.ps1 runs only on Windows; use the Linux setup for this environment'; exit 1 }
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$xperiflow = Join-Path $Repos 'xperiflow'
$synapse = Join-Path $Repos 'synapse'
$kyber = Join-Path $Repos 'Kyber'
$condaRoot = Join-Path $env:LOCALAPPDATA 'miniconda3'
$work = Join-Path $env:ProgramData 'forecast-react-setup'
$minSqlpackage = [version]'170.3.93.6'
# Project bacpacs carry VECTOR columns (FOR_13's TargetEmbeddings), a type SQL Server 2025 (major 17) introduced.
$minSqlMajor = 17
$script:failures = New-Object System.Collections.ArrayList

function Log([string]$Level, [string]$What, [string]$Detail = '') {
  $line = '{0,-4}  {1,-22} {2}' -f $Level, $What, $Detail
  Write-Output $line
  if ($LogFile) { Add-Content -Path $LogFile -Value $line -Encoding utf8 }
}

function Step([string]$Name, [scriptblock]$Body) {
  try { & $Body }
  catch { Log FAIL $Name $_.Exception.Message; [void]$script:failures.Add($Name) }
}

function IsAdmin { ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }

function Download([string]$Url, [string]$OutFile) {
  for ($i = 1; $i -le 4; $i++) {
    try { Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing -TimeoutSec 900; return }
    catch { if ($i -eq 4) { throw "download failed: $Url ($($_.Exception.Message))" }; Start-Sleep -Seconds ([math]::Pow(2, $i + 1)) }
  }
}

function RunExe([string]$Exe, [string[]]$Arguments, [int[]]$Ok = @(0, 3010)) {
  $p = Start-Process -FilePath $Exe -ArgumentList $Arguments -Wait -PassThru -NoNewWindow
  if ($Ok -notcontains $p.ExitCode) { throw "$(Split-Path $Exe -Leaf) exited $($p.ExitCode)" }
}

function Msi([string]$Url, [string]$Name, [string[]]$Props = @()) {
  $msi = Join-Path $work "$Name.msi"
  Download $Url $msi
  RunExe 'msiexec.exe' (@('/i', "`"$msi`"", '/qn', '/norestart', '/l*v', "`"$work\$Name.msi.log`"") + $Props)
  Remove-Item $msi -Force -ErrorAction SilentlyContinue
}

function AddMachinePath([string[]]$Dirs) {
  $current = [Environment]::GetEnvironmentVariable('Path', 'Machine')
  $parts = @($current -split ';' | Where-Object { $_ })
  $added = @($Dirs | Where-Object { $parts -notcontains $_ })
  if ($added) { [Environment]::SetEnvironmentVariable('Path', (($parts + $added) -join ';'), 'Machine') }
}

# Machine and User PATH first, then whatever the agent's process had (C:\exec-daemon ships its own Node 22).
function RefreshPath {
  $fresh = @("$env:ProgramFiles\nodejs") + ([Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';') + ([Environment]::GetEnvironmentVariable('Path', 'User') -split ';')
  $env:Path = ((@($fresh) + ($env:Path -split ';')) | Where-Object { $_ } | Select-Object -Unique) -join ';'
}

function SqlMajorVersion {
  # The default instance's registry id is MSSQL<major>.MSSQLSERVER; 0 when none is installed.
  $id = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL' -ErrorAction SilentlyContinue).MSSQLSERVER
  if ($id -match '^MSSQL(\d+)\.') { [int]$Matches[1] } else { 0 }
}
function FileVersion([string]$Path) { if (Test-Path $Path) { [version]((Get-Item $Path).VersionInfo.FileVersion -replace '[^\d.].*$', '') } }

function TemplateValue([string]$Key) {
  $template = Join-Path $xperiflow '.env.example'
  if (-not (Test-Path $template)) { return '' }
  foreach ($line in Get-Content $template) {
    if ($line -match "^\s*$Key\s*=\s*(.*?)\s*$") { return $Matches[1].Trim('"', "'") }
  }
  ''
}

function Invoke-LocalSql([string]$Query) {
  $exe = Join-Path $Tools 'bin\sqlcmd.exe'
  $out = & $exe -S localhost -E -C -b -h -1 -W -Q "SET NOCOUNT ON; $Query" 2>&1
  if ($LASTEXITCODE -ne 0) { throw "sqlcmd: $out" }
  $out
}

# ---------------------------------------------------------------- install: machine-wide (elevated)
function Install-Machine {
  New-Item -ItemType Directory -Force $work, "$Tools\bin" | Out-Null

  Step 'powershell 7' {
    if (Test-Path "$env:ProgramFiles\PowerShell\7\pwsh.exe") { Log OK 'powershell 7' 'already installed'; return }
    # 7.7 ships no MSI, only zips.
    $rel = Invoke-RestMethod -UseBasicParsing 'https://api.github.com/repos/PowerShell/PowerShell/releases/latest'
    $asset = $rel.assets | Where-Object { $_.name -match '^PowerShell-[\d.]+-win-x64\.zip$' } | Select-Object -First 1
    if (-not $asset) { throw "no win-x64 zip in PowerShell $($rel.tag_name)" }
    $zip = Join-Path $work 'pwsh.zip'; Download $asset.browser_download_url $zip
    Expand-Archive $zip "$env:ProgramFiles\PowerShell\7" -Force; Remove-Item $zip -Force
    Log OK 'powershell 7' "installed $($rel.tag_name) in $env:ProgramFiles\PowerShell\7"
  }
  AddMachinePath @("$env:ProgramFiles\PowerShell\7")

  Step 'node 24' {
    $node = "$env:ProgramFiles\nodejs\node.exe"
    if ((Test-Path $node) -and ((& $node --version) -match '^v24\.')) { Log OK 'node 24' (& $node --version); return }
    $sums = (Invoke-WebRequest -UseBasicParsing 'https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt').Content
    $file = [regex]::Match($sums, 'node-v24\.[\d.]+-x64\.msi').Value
    Msi "https://nodejs.org/dist/latest-v24.x/$file" 'node24'
    Log OK 'node 24' "installed $file into $env:ProgramFiles\nodejs"
  }

  Step 'azure cli' {
    if (Test-Path "$env:ProgramFiles\Microsoft SDKs\Azure\CLI2\wbin\az.cmd") { Log OK 'azure cli' 'already installed'; return }
    Msi 'https://aka.ms/installazurecliwindowsx64' 'azure-cli'
    Log OK 'azure cli' 'installed'
  }

  Step 'odbc driver 18' {
    if (Test-Path 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Driver 18 for SQL Server') { Log OK 'odbc driver 18' 'already installed'; return }
    Msi 'https://go.microsoft.com/fwlink/?linkid=2307162' 'msodbcsql18' @('IACCEPTMSODBCSQLLICENSETERMS=YES')
    Log OK 'odbc driver 18' 'installed'
  }

  Step 'azcopy' {
    if (Test-Path "$Tools\bin\azcopy.exe") { Log OK 'azcopy' 'already installed'; return }
    $zip = Join-Path $work 'azcopy.zip'; Download 'https://aka.ms/downloadazcopy-v10-windows' $zip
    $dir = Join-Path $work 'azcopy'; Expand-Archive $zip $dir -Force
    Copy-Item (Get-ChildItem $dir -Recurse -Filter azcopy.exe | Select-Object -First 1).FullName "$Tools\bin\azcopy.exe" -Force
    Remove-Item $zip, $dir -Recurse -Force
    Log OK 'azcopy' "$Tools\bin\azcopy.exe"
  }

  Step 'sqlcmd' {
    if (Test-Path "$Tools\bin\sqlcmd.exe") { Log OK 'sqlcmd' 'already installed (go-sqlcmd)'; return }
    $zip = Join-Path $work 'sqlcmd.zip'; Download 'https://github.com/microsoft/go-sqlcmd/releases/latest/download/sqlcmd-windows-amd64.zip' $zip
    $dir = Join-Path $work 'sqlcmd'; Expand-Archive $zip $dir -Force
    Copy-Item (Get-ChildItem $dir -Recurse -Filter sqlcmd.exe | Select-Object -First 1).FullName "$Tools\bin\sqlcmd.exe" -Force
    Remove-Item $zip, $dir -Recurse -Force
    Log OK 'sqlcmd' "$Tools\bin\sqlcmd.exe (go-sqlcmd)"
  }

  Step 'sqlpackage' {
    $exe = "$Tools\sqlpackage\sqlpackage.exe"
    if ((FileVersion $exe) -ge $minSqlpackage) { Log OK 'sqlpackage' "$(FileVersion $exe)"; return }
    $zip = Join-Path $work 'sqlpackage.zip'; Download 'https://aka.ms/sqlpackage-windows' $zip
    if (Test-Path "$Tools\sqlpackage") { Remove-Item "$Tools\sqlpackage" -Recurse -Force }
    Expand-Archive $zip "$Tools\sqlpackage" -Force; Remove-Item $zip -Force
    Log OK 'sqlpackage' "$(FileVersion $exe) in $Tools\sqlpackage"
  }
  AddMachinePath @("$Tools\bin", "$Tools\sqlpackage")

  if (-not $SkipSqlServer) {
    Step 'sql server' {
      $major = SqlMajorVersion
      if ($major -ge $minSqlMajor) { Log OK 'sql server' "MSSQLSERVER already installed (SQL Server major $major)"; return }
      # The SSEI bootstrapper (/ACTION=Download /QUIET) hangs on these VMs; the ISO doesn't.
      $iso = Join-Path $work (Split-Path $SqlIsoUrl -Leaf)
      Download $SqlIsoUrl $iso
      $image = Mount-DiskImage -ImagePath $iso -PassThru
      try {
        $drive = ($image | Get-Volume).DriveLetter
        if ($major) {
          # An older default instance (a snapshot built with SQL Server 2022) is upgraded in place, keeping its logins and DBs.
          RunExe "${drive}:\setup.exe" @('/Q', '/ACTION=Upgrade', '/IACCEPTSQLSERVERLICENSETERMS', '/SUPPRESSPRIVACYSTATEMENTNOTICE',
            '/INSTANCENAME=MSSQLSERVER', '/UPDATEENABLED=0', '/INDICATEPROGRESS=0')
        } else {
          $saPassword = 'Sa1!' + [guid]::NewGuid().ToString('N')
          $admins = "`"$env:COMPUTERNAME\$env:USERNAME`" `"BUILTIN\Administrators`""
          RunExe "${drive}:\setup.exe" @('/Q', '/ACTION=Install', '/IACCEPTSQLSERVERLICENSETERMS', '/SUPPRESSPRIVACYSTATEMENTNOTICE',
            '/FEATURES=SQLENGINE', '/INSTANCENAME=MSSQLSERVER', "/SQLSYSADMINACCOUNTS=$admins", '/SECURITYMODE=SQL', "/SAPWD=`"$saPassword`"",
            '/TCPENABLED=1', '/UPDATEENABLED=0', '/SQLSVCSTARTUPTYPE=Automatic', '/INDICATEPROGRESS=0')
        }
      } finally { Dismount-DiskImage -ImagePath $iso | Out-Null; Remove-Item $iso -Force -ErrorAction SilentlyContinue }
      $now = SqlMajorVersion
      if ($now -lt $minSqlMajor) { throw "SQL Server setup finished but MSSQLSERVER reports major $now; see C:\Program Files\Microsoft SQL Server\*\Setup Bootstrap\Log\Summary.txt" }
      Log OK 'sql server' "SQL Server 2025 Developer $(if ($major) { "upgraded from major $major" } else { 'installed (sa password random and discarded; use Windows auth or the .env login)' })"
    }
    Step 'sql config' {
      Set-Service MSSQLSERVER -StartupType Automatic
      if ((Get-Service MSSQLSERVER).Status -ne 'Running') { Start-Service MSSQLSERVER }
      $user = TemplateValue 'SQL_USER'; $password = TemplateValue 'SQL_PASSWORD'
      if ($user -and $password -and $password -notmatch '\{\{') {
        $sql = Join-Path $work 'login.sql'
        $u = $user -replace ']', ']]'; $p = $password -replace "'", "''"
        Set-Content -Path $sql -Encoding utf8 -Value @"
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = N'$($user -replace "'", "''")')
  CREATE LOGIN [$u] WITH PASSWORD = N'$p', CHECK_POLICY = OFF;
ELSE
  ALTER LOGIN [$u] WITH PASSWORD = N'$p', CHECK_POLICY = OFF;
ALTER SERVER ROLE sysadmin ADD MEMBER [$u];
"@
        & icacls $sql /inheritance:r /grant:r "$($env:USERNAME):(F)" *> $null
        & "$Tools\bin\sqlcmd.exe" -S localhost -E -C -b -i $sql *> $null
        $code = $LASTEXITCODE; Remove-Item $sql -Force
        if ($code -ne 0) { throw 'could not create the .env.example SQL login' }
        Log OK 'sql login' 'the .env.example SQL_USER exists as sysadmin (value not shown)'
      } else { Log WARN 'sql login' 'no usable SQL_USER/SQL_PASSWORD in xperiflow\.env.example; archive.py needs a SQL login' }
      Invoke-LocalSql "EXEC sp_configure 'show advanced options', 1; RECONFIGURE; EXEC sp_configure 'max server memory (MB)', $SqlMaxMemoryMb; RECONFIGURE;" | Out-Null
      Log OK 'sql memory' "max server memory $SqlMaxMemoryMb MB (the pull's imports grew SQL Server to 13.5 GB uncapped)"
      $backups = Join-Path $xperiflow 'database_backups'
      New-Item -ItemType Directory -Force $backups | Out-Null
      & icacls $backups /grant 'NT SERVICE\MSSQLSERVER:(OI)(CI)M' *> $null
      Log OK 'backup folder' "$backups writable by the SQL service (archive.py BACKUP TO DISK)"
    }
  }

  Step 'defender exclusions' {
    if (-not (Get-Command Add-MpPreference -ErrorAction SilentlyContinue) -or -not (Get-Service WinDefend -ErrorAction SilentlyContinue)) { Log SKIP 'defender exclusions' 'Defender not present'; return }
    $paths = @('C:\Program Files\Microsoft SQL Server', (Join-Path $xperiflow 'environment\cloud_sync\work'), (Join-Path $xperiflow 'database_backups'))
    Add-MpPreference -ExclusionPath $paths -ExclusionProcess 'sqlservr.exe', 'sqlpackage.exe', 'azcopy.exe'
    Log OK 'defender exclusions' 'SQL Server, cloud_sync\work, database_backups (avoids HYT00 after imports)'
  }
}

# ---------------------------------------------------------------- install: per user (unelevated, has secrets)
function Install-User {
  RefreshPath

  Step 'sqlpackage (pull bin)' {
    $bin = Join-Path $xperiflow 'environment\cloud_sync\bin\sqlpackage'
    if (-not (Test-Path (Join-Path $xperiflow 'environment\cloud_sync'))) { Log SKIP 'sqlpackage (pull bin)' 'checkout has no environment\cloud_sync'; return }
    if ((FileVersion "$bin\sqlpackage.exe") -ge $minSqlpackage) { Log OK 'sqlpackage (pull bin)' "$(FileVersion "$bin\sqlpackage.exe")"; return }
    if (-not (Test-Path "$Tools\sqlpackage\sqlpackage.exe")) { throw "no $Tools\sqlpackage (machine step failed)" }
    if (Test-Path $bin) { Remove-Item $bin -Recurse -Force }
    New-Item -ItemType Directory -Force $bin | Out-Null
    Copy-Item "$Tools\sqlpackage\*" $bin -Recurse -Force
    Log OK 'sqlpackage (pull bin)' "$(FileVersion "$bin\sqlpackage.exe") in environment\cloud_sync\bin (gitignored)"
  }

  if (-not $SkipPython) {
    Step 'miniconda' {
      if (Test-Path "$condaRoot\condabin\conda.bat") { Log OK 'miniconda' $condaRoot; return }
      $exe = Join-Path $env:TEMP 'Miniconda3-latest-Windows-x86_64.exe'
      Download 'https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe' $exe
      RunExe $exe @('/InstallationType=JustMe', '/RegisterPython=0', '/AddToPath=0', '/S', "/D=$condaRoot")
      Remove-Item $exe -Force
      Log OK 'miniconda' "installed in $condaRoot"
    }
    Step 'pyxperiflow env' {
      $ErrorActionPreference = 'Continue'
      $env:Path = "$condaRoot;$condaRoot\Scripts;$condaRoot\condabin;$condaRoot\Library\bin;$env:Path"
      $py = Join-Path $condaRoot 'envs\pyxperiflow\python.exe'
      if (Test-Path $py) {
        Push-Location $xperiflow; & $py -c 'import environment.cloud_sync.pull_from_cloud' *> $null; $ok = $LASTEXITCODE -eq 0; Pop-Location
        if ($ok) { Log OK 'pyxperiflow env' 'imports environment.cloud_sync.pull_from_cloud'; return }
      }
      if (-not $env:PrivatePipIndex -or -not $env:AZURE_DEV_OPS_PAT) { throw 'PrivatePipIndex and AZURE_DEV_OPS_PAT must be team or environment secrets (install runs without personal secrets)' }
      $env:PYTHON_KEYRING_BACKEND = 'keyring.backends.null.Keyring'
      & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $xperiflow 'environment\local\install_conda_env.ps1') -RepoLocation $Repos
      if ($LASTEXITCODE -ne 0) { throw "install_conda_env.ps1 exited $LASTEXITCODE" }
      Push-Location $xperiflow; & $py -c 'import environment.cloud_sync.pull_from_cloud' 2>&1 | Select-Object -Last 3; $ok = $LASTEXITCODE -eq 0; Pop-Location
      if (-not $ok) { throw 'pyxperiflow cannot import environment.cloud_sync.pull_from_cloud' }
      Log OK 'pyxperiflow env' 'created with xperiflow''s install_conda_env.ps1'
    }
    # install_conda_env.ps1's editable install resolves deps without the private index, so it fails whenever
    # pyproject.toml pins a onestream-* package that install_onestream_packages.ps1 doesn't list.
    Step 'xperiflow cli' {
      $ErrorActionPreference = 'Continue'
      $envDir = Join-Path $condaRoot 'envs\pyxperiflow'
      if (Test-Path "$envDir\Scripts\xperiflow.exe") { Log OK 'xperiflow cli' 'installed (editable)'; return }
      $py = "$envDir\python.exe"
      $pins = Select-String -Path "$xperiflow\pyproject.toml" -Pattern '^\s*"(onestream-[A-Za-z0-9._-]+(\[[^\]]+\])?==[^";]+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value }
      $installed = (& $py -m pip list --format=freeze 2>$null) -join "`n"
      $notFound = @()
      foreach ($pin in $pins) {
        $name = ($pin -replace '\[.*\]', '' -split '==')[0]
        if ($installed -match "(?im)^$(([regex]::Escape($name)) -replace '\\?[-_.]', '[-_.]')==") { continue }
        & $py -m pip install --no-input --no-user $pin --extra-index-url $env:PrivatePipIndex *> $null
        if ($LASTEXITCODE -ne 0) { $notFound += $pin }
      }
      & $py -m pip install --no-input --no-user --no-deps --editable $xperiflow *> $null
      if (-not (Test-Path "$envDir\Scripts\xperiflow.exe")) { throw 'pip install --editable xperiflow did not create Scripts\xperiflow.exe' }
      $note = if ($notFound) { "; pins not on the feed: $($notFound -join ', ')" } else { '' }
      Log OK 'xperiflow cli' "editable install (no deps)$note"
    }
  }

  if (-not $SkipSynapse) {
    Step 'synapse npm ci' {
      $ErrorActionPreference = 'Continue'  # 5.1 turns a native program's stderr into a terminating error under Stop
      if (-not (Test-Path "$synapse\package-lock.json")) { Log SKIP 'synapse npm ci' "no $synapse"; return }
      $lockHash = (Get-FileHash "$synapse\package-lock.json").Hash
      $stamp = Join-Path $synapse 'node_modules\.forecast-react-lock-hash'
      if ((Test-Path "$synapse\node_modules\next") -and (Test-Path $stamp) -and ((Get-Content $stamp) -eq $lockHash)) { Log OK 'synapse npm ci' 'node_modules matches package-lock.json'; return }
      $pat = if ($env:AZURE_DEV_OPS_PAT) { $env:AZURE_DEV_OPS_PAT } elseif ($env:XPF_PACKAGE_PAT) { $env:XPF_PACKAGE_PAT } else { '' }
      $npmrc = Join-Path $synapse '.npmrc'
      $hadNpmrc = Test-Path $npmrc
      if (-not $hadNpmrc) {
        if (-not $pat) { throw 'no .npmrc and no AZURE_DEV_OPS_PAT/XPF_PACKAGE_PAT for the @onestack feed' }
        $feed = '//pkgs.dev.azure.com/AIOperationalAnalytics/_packaging/AIOperationalAnalytics/npm/registry/'
        $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pat))
        [IO.File]::WriteAllText($npmrc, "@onestack:registry=https:$feed`n${feed}:username=ado`n${feed}:_password=$b64`n${feed}:email=npm@example.com`n")
      }
      try {
        Push-Location $synapse
        & "$env:ProgramFiles\nodejs\npm.cmd" ci --no-audit --no-fund 2>&1 | Select-Object -Last 5
        if ($LASTEXITCODE -ne 0) { throw "npm ci exited $LASTEXITCODE" }
        Set-Content -Path $stamp -Value $lockHash
      } finally { Pop-Location; if (-not $hadNpmrc) { Remove-Item $npmrc -Force -ErrorAction SilentlyContinue } }
      Log OK 'synapse npm ci' 'installed (temporary .npmrc removed)'
    }
  }

  if (-not $SkipPlaywright) {
    # Cursor's own image step fetches Playwright through npm/wdb.package-proxy.int-x.ai, which answers 403;
    # the public hosts work from these VMs.
    $env:PLAYWRIGHT_DOWNLOAD_HOST = 'https://cdn.playwright.dev'
    $env:npm_config_registry = 'https://registry.npmjs.org/'
    $preflight = Join-Path $kyber 'skills\kyber\scripts\ensure_playwright.ps1'
    Step 'playwright (os-test-ui)' {
      if (-not (Test-Path $preflight)) { Log SKIP 'playwright (os-test-ui)' "no Kyber checkout at $kyber"; return }
      $harness = Join-Path $env:LOCALAPPDATA 'os-test-ui\harness'
      New-Item -ItemType Directory -Force $harness | Out-Null
      Copy-Item -Recurse -Force (Join-Path $kyber 'skills\os-test-ui\scripts\harness\*') $harness
      Copy-Item -Force (Join-Path $kyber 'skills\os-test-ui\scripts\harness\.npmrc') $harness
      $out = & $preflight -Dir $harness -InstallHere
      $out | ForEach-Object { Log '' '' "  $_" }
      if ($LASTEXITCODE -ne 0) { throw 'ensure_playwright.ps1 not ready for the os-test-ui harness' }
      Log OK 'playwright (os-test-ui)' $harness
    }
    Step 'playwright (synapse)' {
      if (-not (Test-Path $preflight) -or -not (Test-Path "$synapse\node_modules\@playwright\test")) { Log SKIP 'playwright (synapse)' 'no Kyber preflight or no Synapse node_modules'; return }
      $out = & $preflight -Dir $synapse
      $out | ForEach-Object { Log '' '' "  $_" }
      if ($LASTEXITCODE -ne 0) { throw 'ensure_playwright.ps1 not ready for Synapse''s @playwright/test' }
      Log OK 'playwright (synapse)' 'Chromium for Synapse''s pinned version (synapse-live-env sign-in)'
    }
  }

  # Agent shells run `powershell -File` with profiles, but their PATH starts with C:\exec-daemon (node and npx v22).
  Step 'powershell profile' {
    $profileFile = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'WindowsPowerShell\profile.ps1'
    New-Item -ItemType Directory -Force (Split-Path $profileFile) | Out-Null
    $begin = '#region forecast-react-setup'; $end = '#endregion forecast-react-setup'
    $block = @"
$begin
`$env:Path = ((@("`$env:ProgramFiles\nodejs") + (`$env:Path -split ';') + ([Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';') + ([Environment]::GetEnvironmentVariable('Path', 'User') -split ';')) | Where-Object { `$_ } | Select-Object -Unique) -join ';'
$end
"@
    $text = if (Test-Path $profileFile) { [IO.File]::ReadAllText($profileFile) } else { '' }
    $text = [regex]::Replace($text, "(?s)\r?\n?$([regex]::Escape($begin)).*?$([regex]::Escape($end))", '')
    [IO.File]::WriteAllText($profileFile, $text.TrimEnd() + "`r`n" + $block + "`r`n")
    if (Test-Path "$condaRoot\Scripts\conda.exe") { & "$condaRoot\Scripts\conda.exe" config --set auto_activate false *> $null }  # pragma: allowlist secret
    Log OK 'powershell profile' "$profileFile puts Node 24 first and adds new Machine/User PATH entries; conda base not auto-activated"
  }
}

# ---------------------------------------------------------------- start (each agent boot)
function Start-Agent {
  Step 'sql server running' {
    $svc = Get-Service MSSQLSERVER -ErrorAction SilentlyContinue
    if (-not $svc) { Log WARN 'sql server running' 'MSSQLSERVER not installed'; return }
    if ($svc.Status -ne 'Running') {
      try { Start-Service MSSQLSERVER } catch { Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '-NoProfile -Command Start-Service MSSQLSERVER' }
    }
    Log OK 'sql server running' (Get-Service MSSQLSERVER).Status
  }
  Step 'xperiflow .env' {
    $envFile = Join-Path $xperiflow '.env'
    if (Test-Path $envFile) { Log OK 'xperiflow .env' 'present (not read)'; return }
    $text = Get-Content (Join-Path $xperiflow '.env.example') -Raw
    # One site name per agent: SITE_NAME keys the local blob containers in the shared dev storage account.
    $agentId = [guid]::NewGuid().ToString('N').Substring(0, 8)
    $tokens = @{ USERNAME = "cursor-$agentId"; COMPUTERNAME = 'localhost'; AZURE_APIM_BASE_URL = 'https://apimaisgeusdev-008.azure-api.net/';
                 AZURE_OPENAI_API_VERSION = '2025-03-01-preview'; ONESTREAM_AI_ROUTING_INSTANCE_REGION = 'eastus' }
    $text = [regex]::Replace($text, '\{\{(\w+)\}\}', {
        param($m) $k = $m.Groups[1].Value
        if ($tokens.ContainsKey($k)) { $tokens[$k] } elseif ([Environment]::GetEnvironmentVariable($k)) { [Environment]::GetEnvironmentVariable($k) } else { $m.Value } })
    [IO.File]::WriteAllText($envFile, $text)
    & icacls $envFile /inheritance:r /grant:r "$($env:USERNAME):(F)" *> $null
    $left = @([regex]::Matches($text, '\{\{(\w+)\}\}') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    if ($left) { Log WARN 'xperiflow .env' "written; unfilled (add as Cursor secrets if needed): $($left -join ', ')" }
    else { Log OK 'xperiflow .env' 'written from .env.example (values not shown)' }
  }
  Step 'synapse .env' {
    $envFile = Join-Path $synapse '.env'
    if (Test-Path $envFile) { Log OK 'synapse .env' 'present (not read)'; return }
    if (-not (Test-Path "$synapse\.env.example")) { Log SKIP 'synapse .env' "no $synapse\.env.example"; return }
    Copy-Item "$synapse\.env.example" $envFile
    Log OK 'synapse .env' 'copied from .env.example (os-test-ui and live_env override it with .env.local)'
  }
  # os-test-ui runs npm ci in its worktrees with this .npmrc; written per boot so the PAT never lands in the snapshot.
  Step 'synapse .npmrc' {
    $npmrc = Join-Path $synapse '.npmrc'
    if (Test-Path $npmrc) { Log OK 'synapse .npmrc' 'present (not read)'; return }
    $pat = if ($env:AZURE_DEV_OPS_PAT) { $env:AZURE_DEV_OPS_PAT } elseif ($env:XPF_PACKAGE_PAT) { $env:XPF_PACKAGE_PAT } else { '' }
    if (-not $pat) { Log WARN 'synapse .npmrc' 'no AZURE_DEV_OPS_PAT or XPF_PACKAGE_PAT; npm ci of @onestack/* needs one (or az login + npm run npmauth)'; return }
    $feed = '//pkgs.dev.azure.com/AIOperationalAnalytics/_packaging/AIOperationalAnalytics/npm/registry/'
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pat))
    [IO.File]::WriteAllText($npmrc, "@onestack:registry=https:$feed`n${feed}:username=ado`n${feed}:_password=$b64`n${feed}:email=npm@example.com`n")
    & icacls $npmrc /inheritance:r /grant:r "$($env:USERNAME):(F)" *> $null
    Log OK 'synapse .npmrc' 'written from the PAT secret (gitignored; not in the snapshot)'
  }
}

# ---------------------------------------------------------------- check (read-only)
function Check-All {
  RefreshPath
  $env:Path = "$condaRoot\condabin;$env:Path"
  function Has([string]$What, [scriptblock]$Probe, [string]$Fix) {
    try { $v = & $Probe; if ($v) { Log OK $What "$v" } else { Log FAIL $What $Fix; [void]$script:failures.Add($What) } }
    catch { Log FAIL $What "$Fix ($($_.Exception.Message))"; [void]$script:failures.Add($What) }
  }
  Has 'pwsh' { & "$env:ProgramFiles\PowerShell\7\pwsh.exe" -NoProfile -Command '$PSVersionTable.PSVersion.ToString()' } 'install PowerShell 7'
  Has 'node 24' { $v = & "$env:ProgramFiles\nodejs\node.exe" --version; if ($v -match '^v24\.') { "$v (prepend $env:ProgramFiles\nodejs to PATH: C:\exec-daemon\node.exe is v22)" } } 'Node 24 not in Program Files\nodejs'
  Has 'npm' { & "$env:ProgramFiles\nodejs\npm.cmd" --version } 'npm missing'
  Has 'az' { (& az version -o json 2>$null | ConvertFrom-Json).'azure-cli' } 'install the Azure CLI'
  Has 'azcopy' { (& azcopy --version) -join ' ' } 'install azcopy'
  Has 'sqlcmd' { (& sqlcmd --version 2>&1 | Select-Object -First 1) } 'install go-sqlcmd'
  Has 'sqlpackage' { $v = FileVersion "$Tools\sqlpackage\sqlpackage.exe"; if ($v -ge $minSqlpackage) { "$v" } } "sqlpackage $minSqlpackage+ missing"
  Has 'sqlpackage (pull bin)' { $v = FileVersion (Join-Path $xperiflow 'environment\cloud_sync\bin\sqlpackage\sqlpackage.exe'); if ($v -ge $minSqlpackage) { "$v" } } 'not in environment\cloud_sync\bin'
  Has 'odbc driver 18' { if (Test-Path 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Driver 18 for SQL Server') { 'registered' } } 'install msodbcsql18'
  Has 'sql (windows auth)' { (Invoke-LocalSql 'SELECT CAST(SERVERPROPERTY(''ProductVersion'') AS varchar) + '' '' + CAST(SERVERPROPERTY(''Edition'') AS varchar)') -join '' } 'SQL Server does not answer with Windows auth'
  Has 'sql server 2025' { $m = SqlMajorVersion; if ($m -ge $minSqlMajor) { "major $m" } } "MSSQLSERVER is older than SQL Server 2025 (major $minSqlMajor), so bacpacs with VECTOR columns fail to import; rerun install to upgrade it"
  Has 'sql (.env login)' {
    $u = TemplateValue 'SQL_USER'; $p = TemplateValue 'SQL_PASSWORD'
    $env:SQLCMDPASSWORD = $p; & "$Tools\bin\sqlcmd.exe" -S localhost -U $u -C -b -Q 'SELECT 1' *> $null; $ok = $LASTEXITCODE -eq 0; Remove-Item env:SQLCMDPASSWORD
    if ($ok) { 'SQL auth login works (value not shown)' } } 'the .env.example SQL login cannot sign in'
  Has 'pyxperiflow' {
    $probe = Join-Path $env:TEMP 'forecast-react-probe.py'
    Set-Content -Path $probe -Encoding ascii -Value 'import environment.cloud_sync.pull_from_cloud, pyodbc; print("imports ok; " + ", ".join(d for d in pyodbc.drivers() if "18" in d))'
    $env:PYTHONPATH = $xperiflow; Push-Location $xperiflow
    try { & "$condaRoot\envs\pyxperiflow\python.exe" $probe 2>$null | Select-Object -Last 1 } finally { Pop-Location; Remove-Item env:PYTHONPATH; Remove-Item $probe -ErrorAction SilentlyContinue } } 'pyxperiflow env missing or broken'
  Has 'xperiflow cli' { $pip = & "$condaRoot\envs\pyxperiflow\python.exe" -m pip show xperiflow 2>$null; if ((Test-Path "$condaRoot\envs\pyxperiflow\Scripts\xperiflow.exe") -and $pip) { ($pip | Select-String '^Version:').Line + ' (editable)' } } 'xperiflow package not installed in pyxperiflow'
  Has 'synapse node_modules' { if (Test-Path "$synapse\node_modules\@onestack") { 'node_modules\@onestack present' } } 'run install (npm ci)'
  Has 'playwright chromium' { $d = "$env:LOCALAPPDATA\ms-playwright"; (Get-ChildItem $d -Directory -Filter 'chromium*' -ErrorAction SilentlyContinue).Name -join ', ' } 'no Playwright Chromium downloaded'
  Has 'microsoft edge' { (Get-Item "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe").VersionInfo.ProductVersion } 'no Edge (Playwright channel msedge fallback)'
}

# ---------------------------------------------------------------- main
if (-not $LogFile) { New-Item -ItemType Directory -Force $work | Out-Null; $LogFile = Join-Path $work "$Phase.log" }
switch ($Phase) {
  'install' {
    if ($AdminStep) { Install-Machine; if ($script:failures.Count) { exit 1 }; exit 0 }
    if (IsAdmin) { Install-Machine }
    elseif ((Get-ItemProperty 'HKLM:\SOFTWARE\Anyrun\ConsoleUser' -ErrorAction SilentlyContinue).Elevation -eq 'AdminApproval') {
      $adminLog = Join-Path $env:TEMP 'forecast-react-admin.log'
      Remove-Item $adminLog -ErrorAction SilentlyContinue
      $argList = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Phase install -AdminStep -Repos `"$Repos`" -Tools `"$Tools`" -SqlMaxMemoryMb $SqlMaxMemoryMb -LogFile `"$adminLog`"" + $(if ($SkipSqlServer) { ' -SkipSqlServer' } else { '' })
      $p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden -ArgumentList $argList
      if (Test-Path $adminLog) { Get-Content $adminLog }
      if ($p.ExitCode -ne 0) { Log FAIL 'machine steps' "elevated part exited $($p.ExitCode)"; [void]$script:failures.Add('machine steps') }
    } else { Log FAIL 'machine steps' 'not elevated and no AdminApproval elevation; this VM cannot install SQL Server, MSIs or PATH entries'; [void]$script:failures.Add('machine steps') }
    Install-User
  }
  'start' { Start-Agent }
  'check' { Check-All }
}
Write-Output ''
if ($script:failures.Count) { Write-Output "FAILED: $($script:failures -join ', ')"; exit 1 }
Write-Output "Phase $Phase done."
exit 0
