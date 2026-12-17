<#
.SYNOPSIS
  Print the path of Kyber's Playwright preflight (ensure_playwright.ps1, or .sh with -Shell sh).

.DESCRIPTION
  Looks in, in order:
    1. -Kyber, the kyber skill folder (`<kyber>` in a Kyber run)
    2. a kyber skill beside this one (the Kyber plugin, or skills Kyber's installer copied)
    3. $KYBER_HOME/kyber/skills/kyber, else ~/.kyber/kyber/skills/kyber (the clone Kyber's installer and
       kyber_config.py keep), which is where a team layer's or personal copy of os-test-ui finds it
  Prints the first path that exists and exits 0. Otherwise prints a FAIL line naming every folder it looked in
  and exits 1.

.EXAMPLE
  $preflight = & $skill\scripts\find_preflight.ps1 -Kyber '<kyber>'
#>
param(
  [string]$Kyber = '',
  [ValidateSet('ps1', 'sh')][string]$Shell = 'ps1'
)
$file = "ensure_playwright.$Shell"
$kyberHome = if ($env:KYBER_HOME) { $env:KYBER_HOME } else { Join-Path ([Environment]::GetFolderPath('UserProfile')) '.kyber' }
$candidates = @()
if ($Kyber -and $Kyber -notmatch '^<.*>$') { $candidates += Join-Path $Kyber 'scripts' }
$candidates += Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'kyber/scripts'
$candidates += Join-Path $kyberHome 'kyber/skills/kyber/scripts'

foreach ($dir in $candidates) {
  $path = Join-Path $dir $file
  if (Test-Path -LiteralPath $path -PathType Leaf) { Write-Output (Resolve-Path -LiteralPath $path).Path; exit 0 }
}
Write-Output ("FAIL  playwright preflight   no Kyber {0}; looked in {1}. Install Kyber (its scripts/install.ps1 or install.sh clones it into {2}), or pass -Kyber with the kyber skill folder." -f $file, ($candidates -join ', '), (Join-Path $kyberHome 'kyber'))
exit 1
