<#
.SYNOPSIS
  This machine's public egress IP, and whether Azure's network rules for Cursor cloud agents let it through.

.DESCRIPTION
  Get-CursorEgressReport samples the egress IP a few times (a Cursor VM changes IP between connections) and checks
  each one against the allowlisted anyrun /26 blocks in ..\cursor-egress.json. It also fetches Cursor's live list
  (https://cursor.com/docs/ips.json) to name an IP's cluster and to WARN when the published anyrun blocks no longer
  match the committed ones. Returns @(level, what, detail) rows for the caller's Report.
  Tests set STUB_EGRESS_IP (comma-separated IPs) and STUB_CURSOR_IPS (the list's JSON, or 'offline').
#>

$script:DefaultData = Join-Path $PSScriptRoot '../cursor-egress.json'

function ConvertTo-IpNumber([string]$Ip) {
  $b = ([System.Net.IPAddress]::Parse($Ip)).GetAddressBytes()
  [Array]::Reverse($b)
  [uint64][BitConverter]::ToUInt32($b, 0)
}

function Test-IpInCidr([string]$Ip, [string]$Cidr) {
  $net, $bits = $Cidr -split '/'
  $mask = [uint64]4294967296 - ([uint64]1 -shl (32 - [int]$bits))
  ((ConvertTo-IpNumber $Ip) -band $mask) -eq ((ConvertTo-IpNumber $net) -band $mask)
}

function Get-EgressIps([int]$Samples = 3) {
  if ($env:STUB_EGRESS_IP) { return @($env:STUB_EGRESS_IP -split ',' | Where-Object { $_ } | Select-Object -Unique) }
  $ips = foreach ($i in 1..$Samples) {
    try { (Invoke-RestMethod -TimeoutSec 10 'https://api.ipify.org').ToString().Trim() } catch { }
  }
  @($ips | Where-Object { $_ -match '^\d{1,3}(\.\d{1,3}){3}$' } | Select-Object -Unique)
}

function Get-LiveCursorRanges([string]$Url) {
  if ($env:STUB_CURSOR_IPS) {
    if ($env:STUB_CURSOR_IPS -eq 'offline') { return $null }
    return ($env:STUB_CURSOR_IPS | ConvertFrom-Json).cloudAgents
  }
  try { (Invoke-RestMethod -TimeoutSec 10 $Url).cloudAgents } catch { $null }
}

function Find-Cluster($Ranges, [string]$Ip) {
  if (-not $Ranges) { return $null }
  foreach ($p in $Ranges.PSObject.Properties) {
    foreach ($cidr in @($p.Value)) { if (Test-IpInCidr $Ip $cidr) { return [pscustomobject]@{ Name = $p.Name; Cidr = $cidr } } }
  }
  $null
}

function Get-CursorEgressReport {
  param([string]$Data = $script:DefaultData, [string[]]$Ips)
  $doc = Get-Content $Data -Raw | ConvertFrom-Json
  $rows = New-Object System.Collections.Generic.List[object]
  if (-not $Ips) { $Ips = Get-EgressIps }
  if (-not $Ips) { $rows.Add(@('WARN', 'egress', 'could not find this machine''s public IP (api.ipify.org); can''t tell whether Azure''s Cursor rules let it through')); return , $rows }

  $blocks = $doc.allowlisted.PSObject.Properties | ForEach-Object { "$($_.Value) ($($_.Name -replace '^anyrun-aws-', ''))" }
  $live = Get-LiveCursorRanges $doc.source
  if ($live) {
    $published = @($live.PSObject.Properties | Where-Object Name -like 'anyrun-*' | ForEach-Object { "$($_.Name)=$(@($_.Value) -join ',')" } | Sort-Object)
    $committed = @($doc.allowlisted.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" } | Sort-Object)
    if (($published -join ';') -ne ($committed -join ';')) {
      $rows.Add(@('WARN', 'cursor ranges', "$($doc.source) now lists anyrun blocks $($published -join '; '), not the allowlisted ones from $($doc.snapshot). Cursor rotated its egress: the Azure rules and cursor-egress.json need the new blocks (README.md, Cloud agents: network and roles)"))
    }
  }

  foreach ($ip in $Ips) {
    $allowed = $doc.allowlisted.PSObject.Properties | Where-Object { Test-IpInCidr $ip $_.Value } | Select-Object -First 1
    if ($allowed) {
      $rows.Add(@('OK', 'egress', "$ip is in $($allowed.Value) ($($allowed.Name)), allowlisted for Cursor cloud agents on the QA SQL servers, sgdsaisqa2ais2 and the vaults"))
      continue
    }
    $cluster = Find-Cluster $live $ip
    if ($live -and -not $cluster) {
      $rows.Add(@('OK', 'egress', "$ip is not a Cursor cloud-agent address (a laptop or office IP): the Cursor rules don't apply, and the pull's own temporary /32 rule covers it"))
      continue
    }
    $legacy = $cluster -and $cluster.Name -notlike 'anyrun-*'
    $where = if ($legacy) { "Cursor's legacy cluster $($cluster.Name) ($($cluster.Cidr)); the vaults allow it, SQL and storage don't" }
             elseif ($cluster) { "Cursor's $($cluster.Name) ($($cluster.Cidr)), which is not in cursor-egress.json yet" }
             else { "Cursor's live list couldn't be fetched to say whose address it is" }
    $expect = 'SQL error 40615 and storage 403 AuthorizationFailure on sgdsaisqa2ais2' + $(if ($legacy) { '' } else { ', and vault 403 ForbiddenByFirewall' })
    $rows.Add(@('WARN', 'egress', "$ip is outside the allowlisted Cursor blocks $($blocks -join ', '): $where. From here expect $expect. Fix: an admin with Contributor on the resource group adds the range to the SQL, storage and vault firewalls, or rerun on another VM (README.md, Cloud agents: network and roles)"))
  }
  , $rows
}

function Test-CursorCloudAgent {
  # Same rule as kyber_config.is_cloud: KYBER_CLOUD decides, else CLOUD_AGENT_* variables or /agent/repos
  if ($env:KYBER_CLOUD) { return $env:KYBER_CLOUD.Trim().ToLower() -notin '0', 'false', 'no' }
  [bool](Get-ChildItem Env: | Where-Object { $_.Name -like 'CLOUD_AGENT_*' } | Select-Object -First 1) -or (Test-Path '/agent/repos' -PathType Container)
}

Export-ModuleMember -Function Get-CursorEgressReport, Get-EgressIps, Test-IpInCidr, Test-CursorCloudAgent
