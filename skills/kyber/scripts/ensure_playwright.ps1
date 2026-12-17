<#
.SYNOPSIS
  Make sure Playwright and a headless Chromium are ready before a UI proof captures anything.

.DESCRIPTION
  The PowerShell twin of ensure_playwright.sh (Windows PowerShell 5.1 or PowerShell 7).
  -Dir          the repo (or harness) whose Playwright to prefer; default: the current folder
  -Version      the @playwright/test version to use; default: Dir's installed copy, else the version
                Dir's package-lock.json or package.json pins, else latest
  -InstallHere  install a missing package into Dir itself (only for a folder Kyber owns, such as the
                os-test-ui harness). Without it a missing package goes to a cache outside the repo, so a
                product repo never gains a file or a dependency
  -Check        detect only; install nothing
  Prints one OK, WARN or FAIL line per item and, when ready, PLAYWRIGHT_DIR= (the folder whose
  node_modules holds the package) and PLAYWRIGHT_VERSION=. Exits 0 when ready, 1 when not.

.EXAMPLE
  & <kyber skill>\scripts\ensure_playwright.ps1 -Dir $home_\harness -InstallHere
#>
param(
  [string]$Dir = (Get-Location).Path,
  [string]$Version = '',
  [switch]$InstallHere,
  [switch]$Check
)
$ErrorActionPreference = 'Continue'
$onLinux = (Test-Path variable:IsLinux) -and $IsLinux
$work = Join-Path ([IO.Path]::GetTempPath()) ("ensure-playwright-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $work | Out-Null
$log = Join-Path $work 'log.txt'

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-20} {2}' -f $Level, $What, $Detail) }

function NotReady([string]$What, [string]$Detail) {
  Report FAIL $What $Detail
  if ((Test-Path $log) -and (Get-Item $log).Length -gt 0) { Get-Content $log -Tail 8 | ForEach-Object { "      | $_" } }
  Write-Output ''
  Write-Output 'Not ready: UI proof cannot run on this machine until this is fixed. Tell the user; do not skip the proof.'
  Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
  exit 1
}

function Why {
  $text = if (Test-Path $log) { Get-Content $log -Raw } else { '' }
  if ($text -match '(?i)ENOTFOUND|EAI_AGAIN|ETIMEDOUT|ECONNREFUSED|ECONNRESET|getaddrinfo|socket hang up|network|proxy|certificate|E403|403 Forbidden') { 'no network, or the registry or download host is blocked' }
  elseif ($text -match '(?i)sudo|password is required|EACCES|EPERM|permission denied|not permitted|Access is denied') { 'no permission (needs sudo, admin, or a writable folder)' }
  elseif ($text -match '(?i)ENOSPC|no space left|not enough space') { 'disk full' }
  else { 'install failed' }
}

function Run([string]$Exe, [string[]]$Arguments) {
  & $Exe @Arguments 2>&1 | Out-File -FilePath $log -Encoding utf8
  return ($LASTEXITCODE -eq 0)
}

# Node reads its scripts from files: Windows PowerShell 5.1 strips the quotes inside a `node -e` argument.
function NodeScript([string]$Name, [string]$Source) { $p = Join-Path $work $Name; Set-Content -Path $p -Value $Source -Encoding ascii; $p }
$pinnedJs = NodeScript 'pinned.js' @'
const fs = require("fs"), path = require("path");
const p = JSON.parse(fs.readFileSync(path.join(process.argv[2], "package.json"), "utf8"));
let lock = {};
try { lock = JSON.parse(fs.readFileSync(path.join(process.argv[2], "package-lock.json"), "utf8")).packages || {}; } catch {}
const d = Object.assign({}, p.optionalDependencies, p.dependencies, p.devDependencies);
for (const n of ["@playwright/test", "playwright"]) if (d[n]) {
  console.log(n + " " + ((lock["node_modules/" + n] || {}).version || d[n]));
  break;
}
'@
$chromiumJs = NodeScript 'chromium.js' @'
process.stdout.write(require(require.resolve(process.argv[3], { paths: [process.argv[2]] })).chromium.executablePath());
'@
$launchJs = NodeScript 'launch.js' @'
const { chromium } = require(require.resolve(process.argv[3], { paths: [process.argv[2]] }));
chromium.launch({ headless: true }).then(b => b.close()).catch(e => { console.error(e.message); process.exit(1); }); // pragma: allowlist secret
'@

if (-not (Test-Path -PathType Container $Dir)) { NotReady 'playwright' "no folder $Dir" }
$Dir = (Resolve-Path $Dir).Path
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { NotReady 'node' 'not on PATH; install Node.js 18 or later first' }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { NotReady 'npm' 'not on PATH; install Node.js 18 or later first' }

function PkgIn([string]$Folder) {
  foreach ($p in '@playwright/test', 'playwright') { if (Test-Path (Join-Path $Folder "node_modules/$p/package.json")) { return $p } }
  return ''
}
function InstalledVersion([string]$Folder, [string]$Pkg) { (Get-Content (Join-Path $Folder "node_modules/$Pkg/package.json") -Raw | ConvertFrom-Json).version }

$pinPkg = ''; $pinSpec = ''
if (Test-Path (Join-Path $Dir 'package.json')) {
  $line = & node $pinnedJs $Dir 2>$null
  if ($line) { $pinPkg, $pinSpec = "$line".Split(' ', 2) }
}

$pkg = PkgIn $Dir
$pkgDir = ''
if ($pkg -and (-not $Version -or $Version -eq (InstalledVersion $Dir $pkg))) {
  $pkgDir = $Dir
  Report OK 'package' "$pkg $(InstalledVersion $Dir $pkg) in $Dir"
} else {
  $pkg = if ($pinPkg) { $pinPkg } else { '@playwright/test' }
  $spec = if ($Version) { $Version } elseif ($pinSpec) { $pinSpec } else { 'latest' }
  if ($InstallHere) { $target = $Dir }
  else {
    $cache = if ($env:KYBER_PLAYWRIGHT_HOME) { $env:KYBER_PLAYWRIGHT_HOME }
             elseif ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'kyber-playwright' }
             elseif ($env:XDG_CACHE_HOME) { Join-Path $env:XDG_CACHE_HOME 'kyber-playwright' }
             else { Join-Path $HOME '.cache/kyber-playwright' }
    $target = Join-Path $cache ($spec -replace '[^A-Za-z0-9._-]', '_')
  }
  if (PkgIn $target) {
    $pkg = PkgIn $target; $pkgDir = $target
    Report OK 'package' "$pkg $(InstalledVersion $target $pkg) in $target"
  } elseif ($Check) {
    NotReady 'package' "$pkg $spec is not installed (run without -Check to install it)"
  } else {
    $source = if ($Version) { '-Version' } elseif ($pinSpec) { "the repo's pin" } else { 'no pin found' }
    Report '...' 'package' "installing $pkg@$spec ($source) into $target"
    try { New-Item -ItemType Directory -Force $target -ErrorAction Stop | Out-Null } catch { $_ | Out-File $log; NotReady 'package' "cannot create ${target}: $(Why)" }
    if ($InstallHere -and $pinSpec -and -not $Version) { $ok = Run 'npm' @('install', '--prefix', $target, '--no-audit', '--no-fund') }
    else { $ok = Run 'npm' @('install', '--prefix', $target, '--no-save', '--no-audit', '--no-fund', "$pkg@$spec") }
    if (-not $ok) { NotReady 'package' "npm could not install $pkg@${spec}: $(Why)" }
    if (-not (PkgIn $target)) { NotReady 'package' "npm finished but $pkg is not under $target" }
    $pkg = PkgIn $target; $pkgDir = $target
    Report OK 'package' "$pkg $(InstalledVersion $pkgDir $pkg) installed in $pkgDir"
  }
}

$cli = Join-Path $pkgDir "node_modules/$pkg/cli.js"
function ChromiumPath { "$(& node $chromiumJs $pkgDir $pkg 2>$null)" }

$browser = ChromiumPath
if ($browser -and (Test-Path $browser)) {
  Report OK 'chromium' $browser
} elseif ($Check) {
  NotReady 'chromium' 'not downloaded for this Playwright version (run without -Check to install it)'
} else {
  $installArgs = @('install', 'chromium')
  if ($onLinux) {
    $root = "$(& id -u)" -eq '0'
    if (-not $root) { & sudo -n true 2>$null; $root = ($LASTEXITCODE -eq 0) } # pragma: allowlist secret
    if ($root) { $installArgs = @('install', '--with-deps', 'chromium') }
    else { Report WARN 'chromium' 'no passwordless sudo, so system libraries are not installed; the launch check below shows if any are missing' }
  }
  Report '...' 'chromium' "installing: playwright $($installArgs -join ' ')"
  if (-not (Run 'node' (@($cli) + $installArgs))) { NotReady 'chromium' "playwright $($installArgs -join ' ') failed: $(Why)" }
  $browser = ChromiumPath
  if (-not ($browser -and (Test-Path $browser))) { NotReady 'chromium' "install finished but no browser at $browser" }
  Report OK 'chromium' $browser
}

if (Run 'node' @($launchJs, $pkgDir, $pkg)) {
  Report OK 'launch' 'headless Chromium starts'
} elseif ((Get-Content $log -Raw) -match '(?i)missing dependencies|shared libraries|install-deps') {
  NotReady 'launch' "Chromium needs system libraries; run: sudo node $cli install-deps chromium"
} else {
  NotReady 'launch' 'headless Chromium does not start'
}

Write-Output "PLAYWRIGHT_DIR=$pkgDir"
Write-Output "PLAYWRIGHT_VERSION=$(InstalledVersion $pkgDir $pkg)"
Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
exit 0
