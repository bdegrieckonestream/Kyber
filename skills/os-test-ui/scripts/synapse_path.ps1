<#
.SYNOPSIS
  Print the user's main Synapse checkout: OS_TEST_UI_SYNAPSE when set, else the first of the usual clone locations
  that holds a package.json (a developer machine's, then a Cursor cloud agent's on Linux or Windows), else this
  platform's usual location, so a FAIL names a path that fits. Runs on Windows PowerShell 5.1 and pwsh 7.
#>
if ($env:OS_TEST_UI_SYNAPSE) { return $env:OS_TEST_UI_SYNAPSE }
$candidates = @('C:\dev\repos\ai-xperiflow\synapse', '/agent/repos/synapse', 'C:\agent\repos\synapse')
$found = $candidates | Where-Object { Test-Path (Join-Path $_ 'package.json') } | Select-Object -First 1
if ($found) { $found } elseif ($env:OS -eq 'Windows_NT') { $candidates[0] } else { $candidates[1] }
