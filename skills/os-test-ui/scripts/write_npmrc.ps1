<#
.SYNOPSIS
  Write a Synapse .npmrc for the @onestack Azure Artifacts feed from a packaging PAT in the environment.

.DESCRIPTION
  Takes the PAT from AZURE_DEV_OPS_PAT, else XPF_PACKAGE_PAT, and prints which one it used (never the value).
  A run launched from the Cursor Teams integration (or any service-account run) gets only team and environment
  secrets, so a personal AZURE_DEV_OPS_PAT is missing there while a team XPF_PACKAGE_PAT may be set.
  Leaves an existing file alone unless -Force. Prints one OK or FAIL line; exits 1 when it writes nothing and
  no file is there. Windows PowerShell 5.1 or pwsh 7, any OS.

.EXAMPLE
  & <skill folder>\scripts\write_npmrc.ps1 -Path C:\agent\repos\synapse\.npmrc
#>
param(
  [Parameter(Mandatory)][string]$Path,
  [switch]$Force
)
$ErrorActionPreference = 'Stop'
function Line([string]$Level, [string]$Detail) { Write-Output ('{0,-4}  {1,-22} {2}' -f $Level, 'synapse .npmrc', $Detail) }

if ((Test-Path -LiteralPath $Path) -and -not $Force) { Line OK "present at $Path (not read)"; exit 0 }
$name = @('AZURE_DEV_OPS_PAT', 'XPF_PACKAGE_PAT') | Where-Object { [Environment]::GetEnvironmentVariable($_) } | Select-Object -First 1
if (-not $name) {
  Line FAIL 'neither AZURE_DEV_OPS_PAT nor XPF_PACKAGE_PAT is set, so npm cannot read @onestack/*. On a cloud agent add one as a team or environment secret (runs launched from Teams get no personal secrets); on a laptop, az login then npm run npmauth in the checkout.'
  exit 1
}
$pat = [Environment]::GetEnvironmentVariable($name)
$feed = '//pkgs.dev.azure.com/AIOperationalAnalytics/_packaging/AIOperationalAnalytics/npm/registry/'
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pat))
[IO.File]::WriteAllText($Path, "@onestack:registry=https:$feed`n${feed}:username=ado`n${feed}:_password=$b64`n${feed}:email=npm@example.com`n")
if ($env:OS -eq 'Windows_NT') { & icacls $Path /inheritance:r /grant:r "$($env:USERNAME):(F)" *> $null } else { & chmod 600 $Path }
Line OK "written at $Path from $name (gitignored; value not shown)"
exit 0
