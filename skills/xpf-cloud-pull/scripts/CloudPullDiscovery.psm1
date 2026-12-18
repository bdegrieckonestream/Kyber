<#
.SYNOPSIS
  Resolve the nine CLOUD_* values of one cloud Xperiflow environment, for check_cloud_pull.ps1 and
  cloud_pull_secrets.ps1. Read-only in Azure; never returns a secret value in a message.

.DESCRIPTION
  The non-secret values need no Azure management-plane role (no Reader). Each key comes from the first source
  that has it:
    1. the process environment (a Cursor environment's secrets),
    2. the entry's "values" in environments.json (optional overrides),
    3. naming conventions (onestream-python AzureConventions) confirmed admin-free: DNS shows the SQL server,
       storage account and the <env>.onestreamtest.com site exist, and the subscription is the one the signed-in
       principal can see (or the one a Key Vault 403 leaks in its resource id),
    4. the Azure management plane as an optional upgrade: one Resource Graph query corrects the convention values
       and reads the VM tags xperiflow boots from, but only for whatever the principal already has Reader on,
    5. for the SQL login only, Key Vault: the entry's vault and secret names, then kv-cs-<env>-<instance>, then
       kv<env>, read under the signed-in identity (the service principal, or a human az login with -HumanLogin).
  QA gate: an entry not marked kind: qa, a prd<N> instance, or a name that looks like production or a customer is
  refused before any call. An environment with no entry is confirmed QA when <env>.onestreamtest.com resolves
  (internal) or a SiteName tag is on onestreamtest.com; a SiteName on any other domain is refused.
  A missing Azure role or vault policy is reported with the role, scope and the az command that grants it, but the
  non-secret values do not depend on it.
#>

$script:ValueKeys = 'CLOUD_SQL_SERVER', 'CLOUD_FRAMEWORK_DATABASE_SCHEMA', 'CLOUD_DATASOURCES_DATABASE_SCHEMA', 'CLOUD_SITE_NAME', 'CLOUD_STORAGE_ACCOUNT_NAME', 'CLOUD_AZURE_RESOURCE_GROUP', 'CLOUD_AZURE_SUBSCRIPTION_ID'
$script:SecretKeys = 'CLOUD_SQL_USER', 'CLOUD_SQL_PASSWORD'
$script:SasVault = 'kvaisqa2'
$script:GraphUrl = 'https://management.azure.com/providers/Microsoft.ResourceGraph/resources?api-version=2022-10-01'

function Get-CloudPullKeys { $script:ValueKeys + $script:SecretKeys }

function Invoke-Az {
  # Not an advanced function: az's -o must reach az, not bind to -OutVariable.
  $all = & az @args 2>&1
  $ok = $LASTEXITCODE -eq 0
  $out = (@($all | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] } | ForEach-Object { "$_" }) -join "`n").Trim()
  $err = (@($all | Where-Object { $_ -is [System.Management.Automation.ErrorRecord] } | ForEach-Object { "$_" }) -join ' ').Trim()
  [pscustomobject]@{ Ok = $ok; Out = $out; Err = $err }
}

function Resolve-CloudHost {
  <# DNS only (no Azure role). Returns Resolves and whether the name is fronted by a private endpoint.
     Tests set STUB_DNS to a JSON map of host -> none|public|privatelink so the suite needs no network. #>
  param([string]$Name)
  if ($env:STUB_DNS) {
    $kind = (($env:STUB_DNS | ConvertFrom-Json).PSObject.Properties | Where-Object Name -eq $Name | Select-Object -First 1).Value
    if (-not $kind) { $kind = 'none' }
    return [pscustomobject]@{ Resolves = ($kind -ne 'none'); PrivateLink = ($kind -eq 'privatelink') }
  }
  if (Get-Command Resolve-DnsName -ErrorAction SilentlyContinue) {
    $r = Resolve-DnsName $Name -ErrorAction SilentlyContinue
    if (-not $r) { return [pscustomobject]@{ Resolves = $false; PrivateLink = $false } } # pragma: allowlist secret
    return [pscustomobject]@{ Resolves = $true; PrivateLink = [bool]($r | Where-Object { "$($_.NameHost)" -like '*privatelink*' }) } # pragma: allowlist secret
  }
  try { [System.Net.Dns]::GetHostEntry($Name) | Out-Null; [pscustomobject]@{ Resolves = $true; PrivateLink = $false } } # pragma: allowlist secret
  catch { [pscustomobject]@{ Resolves = $false; PrivateLink = $false } } # pragma: allowlist secret
}

function Find-KyberSqlPackage {
  <# The sqlpackage Kyber's SQL-auth import runs: -SqlPackage, SQLPACKAGE, on Windows the checkout's
     environment/cloud_sync/bin copy, then PATH and ~/sqlpackage. #>
  param([string]$Xperiflow, [string]$Given)
  $onWindows = $env:OS -eq 'Windows_NT'
  $inBin = if ($onWindows -and $Xperiflow) { (Get-ChildItem (Join-Path $Xperiflow 'environment/cloud_sync/bin') -Recurse -Filter 'sqlpackage.exe' -ErrorAction SilentlyContinue | Select-Object -First 1).FullName }
  $onPath = (Get-Command sqlpackage -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
  $home_ = Join-Path $HOME $(if ($onWindows) { 'sqlpackage/sqlpackage.exe' } else { 'sqlpackage/sqlpackage' })
  @($Given, $env:SQLPACKAGE, $inBin, $onPath, $home_) | Where-Object { $_ -and (Test-Path $_ -PathType Leaf) } | Select-Object -First 1
}

function Get-PublicAccessNote([string]$Resource) {
  <# The cursor-egress.json line that opens this resource's public network to cloud agents, or nothing. #>
  $path = Join-Path $PSScriptRoot '../cursor-egress.json'
  if (-not (Test-Path $path)) { return }
  $doc = Get-Content $path -Raw | ConvertFrom-Json
  $pattern = "(?i)(^|[^a-z0-9-])$([regex]::Escape($Resource))($|[^a-z0-9-])"
  $line = @($doc.resources) | Where-Object { $_ -match $pattern } | Select-Object -First 1
  if ($line) { return "$line allow the anyrun blocks" }
  @($doc.openToAllNetworks) | Where-Object { $_ -match $pattern } | Select-Object -First 1
}

function Get-Tag($Tags, [string]$Name) {
  if (-not $Tags) { return '' }
  $p = $Tags.PSObject.Properties | Where-Object { $_.Name -eq $Name } | Select-Object -First 1
  if ($p) { "$($p.Value)" } else { '' }
}

function Get-RgFromId([string]$Id) { if ($Id -match '(?i)/resourceGroups/([^/]+)') { $Matches[1] } else { '' } }

function ConvertTo-SqlHost([string]$Value) {
  $h = ($Value -replace '^(?i)tcp:', '') -replace ',\d+$', ''
  if ($h -and $h -notmatch '\.') { $h = "$h.database.windows.net" }
  $h
}

function Get-GrantCommand([string]$Role, [string]$Assignee, [string]$Scope) {
  "az role assignment create --role `"$Role`" --assignee $Assignee --scope $Scope"
}

function Get-CloudPullPlan {
  <# The plan before any call: the QA gate, values from the environment and the map, and what is still missing. #>
  param([Parameter(Mandatory)][string]$SourceEnv, [string]$Map)
  $entry = $null
  if ($Map -and (Test-Path $Map)) { $entry = (Get-Content $Map -Raw | ConvertFrom-Json).environments.$SourceEnv }
  $plan = [pscustomobject]@{
    SourceEnv = $SourceEnv; Entry = $entry; Env = ''; Instance = ''
    Values = [ordered]@{}; Sources = @{}; Refusal = ''; QaBy = ''; Confirmed = ''
    Fails = New-Object System.Collections.Generic.List[object]; Warns = New-Object System.Collections.Generic.List[object]
    Oks = New-Object System.Collections.Generic.List[object]; Vault = ''
  }
  if ($SourceEnv -match '^(?<env>[A-Za-z][A-Za-z0-9]*)-(?<inst>[A-Za-z]+\d+)$') { $plan.Env = $Matches.env.ToLower(); $plan.Instance = $Matches.inst.ToLower() }

  if ($entry -and $entry.kind -ne 'qa') { # pragma: allowlist secret
    $plan.Refusal = "$SourceEnv is marked kind: $($entry.kind) in environments.json. Kyber pulls only from QA environments; ask the user"; return $plan
  }
  if ($plan.Instance -match '^prd\d+$') { $plan.Refusal = "$SourceEnv is a prd instance (OneStream production). Kyber pulls only from QA environments; ask the user"; return $plan }
  if (-not $entry) {
    if (-not $plan.Env) { $plan.Refusal = "$SourceEnv is not an <env>-ais<N> name (for example aisqa2-ais2) and has no entry in environments.json. Take the exact environment from the ticket, or ask the user"; return $plan }
    if ($plan.Env -match '(?i)prod|prd|cust|live') { $plan.Refusal = "$SourceEnv looks like a production or customer environment. Kyber pulls only from QA environments; ask the user"; return $plan }
    if ($plan.Instance -notmatch '^ais\d+$') { $plan.Refusal = "$SourceEnv is not an AI Services instance (ais<N>) and has no entry in environments.json; ask the user"; return $plan }
  } else { $plan.QaBy = 'environments.json kind: qa' }

  foreach ($k in Get-CloudPullKeys) {
    $v = [Environment]::GetEnvironmentVariable($k)
    if ($v) { $plan.Values[$k] = $v; $plan.Sources[$k] = 'environment' }
    elseif ($entry -and $entry.values.$k) { $plan.Values[$k] = $entry.values.$k; $plan.Sources[$k] = 'map' }
  }
  $envServer = [Environment]::GetEnvironmentVariable('CLOUD_SQL_SERVER')
  if ($envServer) {
    $mapServer = if ($entry) { $entry.values.CLOUD_SQL_SERVER } else { '' }
    $token = "$($plan.Env)$($plan.Instance)"
    $label = (($envServer -split '\.')[0].ToLower() -replace '[^a-z0-9]', '')
    if (($mapServer -and $envServer -ne $mapServer) -or (-not $mapServer -and $plan.Env -and -not $label.Contains($token))) {
      $plan.Refusal = "CLOUD_SQL_SERVER in this machine's environment is not $SourceEnv's server, so its CLOUD_* variables are for another environment. Run in the Cursor environment for $SourceEnv, or ask the user"
    }
  }
  $plan
}

function Get-MissingValueKeys($Plan) { @($script:ValueKeys | Where-Object { -not $Plan.Values.Contains($_) }) }
function Test-SecretsMissing($Plan) { [bool]@($script:SecretKeys | Where-Object { -not $Plan.Values.Contains($_) }) }
function Test-PlanNeedsAzure($Plan) { -not $Plan.Refusal -and ((Get-MissingValueKeys $Plan) -or (Test-SecretsMissing $Plan) -or -not $Plan.QaBy) }

function Set-Discovered($Plan, [string]$Key, [string]$Value, [string]$Source, [switch]$OverConvention) {
  if (-not $Value) { return }
  $has = $Plan.Values.Contains($Key)
  if (-not $has -or ($OverConvention -and $Plan.Sources[$Key] -eq 'convention' -and $Plan.Values[$Key] -ne $Value)) {
    $Plan.Values[$Key] = $Value; $Plan.Sources[$Key] = $Source
  }
}

function Get-VisibleSubscription {
  $subs = Invoke-Az account list --all --query "[?state=='Enabled'].id" -o tsv
  @($subs.Out -split "`n" | Where-Object { $_ })
}

function Resolve-FromConventions($Plan) {
  <# Admin-free: naming conventions, confirmed by DNS and the subscription the principal can see. No Reader needed. #>
  $name = $Plan.Env; $inst = $Plan.Instance
  if (-not $name) { $Plan.Fails.Add(@('discovery', "can't derive $($Plan.SourceEnv)'s resource names (not <env>-ais<N>); set the missing CLOUD_* keys in the Cursor environment or environments.json")); return }
  $instU = $inst.ToUpper()
  $serverHost = "sql-ds-$name-$inst.database.windows.net"
  $siteHost = "$name.onestreamtest.com"
  $storage = "sgds$name$inst"

  $serverDns = Resolve-CloudHost $serverHost
  $siteDns = Resolve-CloudHost $siteHost
  if (-not $serverDns.Resolves -and -not $siteDns.Resolves) {
    if (-not $Plan.QaBy) {
      $Plan.Fails.Add(@('discovery', "no DNS for $serverHost or $siteHost, so $($Plan.SourceEnv) is not a deployed environment (or its name on the ticket is wrong), and nothing in environments.json confirms it is QA. Check the name with the user"))
      return
    }
    $Plan.Confirmed = 'naming conventions (DNS unconfirmed; QA per environments.json)'
    $Plan.Warns.Add(@('discovery', "no public DNS for $serverHost or ${siteHost}: $($Plan.SourceEnv) may be on a private network. The conventional names are unconfirmed and a public-IP pull may not reach it; pull from inside its network, or confirm the names with the owner"))
  } else {
    $Plan.Confirmed = 'naming conventions, confirmed by DNS (no management-plane role needed)'
  }

  Set-Discovered $Plan 'CLOUD_SQL_SERVER' $serverHost 'convention'
  Set-Discovered $Plan 'CLOUD_AZURE_RESOURCE_GROUP' "rg-ds-$name-$instU" 'convention'
  Set-Discovered $Plan 'CLOUD_FRAMEWORK_DATABASE_SCHEMA' "sqldb-ds-$instU-framework" 'convention'
  Set-Discovered $Plan 'CLOUD_DATASOURCES_DATABASE_SCHEMA' "sqldb-ds-$instU-datasources" 'convention'
  Set-Discovered $Plan 'CLOUD_STORAGE_ACCOUNT_NAME' $storage 'convention'
  Set-Discovered $Plan 'CLOUD_SITE_NAME' "$name.onestreamtest.com-$instU" 'convention'

  if (-not $Plan.QaBy -and $siteDns.Resolves) { $Plan.QaBy = "$siteHost resolves (internal onestreamtest.com)" }
  # A privatelink CNAME only says a private endpoint exists; public access can still be on, as cursor-egress.json records for the resources opened to cloud agents.
  if ($serverDns.PrivateLink) {
    $open = Get-PublicAccessNote "sql-ds-$name-$inst"
    if ($open) { $Plan.Oks.Add(@('cloud sql', "$serverHost has a private endpoint, and its public network is also open: $open (cursor-egress.json). A 40615 at sign-in means this egress IP is outside it")) }
    else { $Plan.Warns.Add(@('cloud sql', "$serverHost has a private endpoint (privatelink DNS). That alone doesn't mean public access is off; the first sign-in tells: 40615 is the firewall (a rule for this IP), 47073 is public access off (pull from inside the environment's network, or ask the owner)")) }
  }
  $storeDns = Resolve-CloudHost "$storage.blob.core.windows.net"
  if ($storeDns.PrivateLink) {
    $open = Get-PublicAccessNote $storage
    if ($open) { $Plan.Oks.Add(@('cloud storage', "$storage has a private endpoint, and its public network is also open: $open (cursor-egress.json)")) }
    else { $Plan.Warns.Add(@('cloud storage', "$storage has a private endpoint (privatelink DNS); its public access may still be on. If a copy answers AuthorizationFailure, use --copy-via-caller-vm, or pull from inside the environment's network")) }
  }

  if (-not $Plan.Values.Contains('CLOUD_AZURE_SUBSCRIPTION_ID')) {
    $subIds = @(Get-VisibleSubscription)
    if ($subIds.Count -eq 1) { Set-Discovered $Plan 'CLOUD_AZURE_SUBSCRIPTION_ID' $subIds[0] 'azure (only visible subscription)' }
  }
}

function Resolve-FromAzureUpgrade($Plan, [string]$Principal) {
  <# Optional: one Resource Graph query corrects the convention values and reads the VM tags, for whatever the
     principal already has Reader on. It never fails the run: with no Reader it returns nothing and conventions stand. #>
  $name = $Plan.Env; $inst = $Plan.Instance
  if (-not $name) { return }
  $rg = "rg-ds-$name-$($inst.ToUpper())"; $server = "sql-ds-$name-$inst"; $storage = "sgds$name$inst"
  $subIds = @(Get-VisibleSubscription)
  if (-not $subIds) { return }
  $query = "resources | where resourceGroup =~ '$rg' or name in~ ('$server', '$storage') or id contains '/servers/$server/' " +
    "| where type in~ ('microsoft.sql/servers', 'microsoft.sql/servers/databases', 'microsoft.storage/storageaccounts', 'microsoft.compute/virtualmachinescalesets', 'microsoft.compute/virtualmachines') " +
    "| project id, name, type, resourceGroup, subscriptionId, tags, fqdn = tostring(properties.fullyQualifiedDomainName)"
  $body = @{ subscriptions = $subIds; query = $query; options = @{ resultFormat = 'objectArray'; '$top' = 1000 } } | ConvertTo-Json -Depth 5 -Compress
  $tmp = [IO.Path]::GetTempFileName()
  try {
    [IO.File]::WriteAllText($tmp, $body)
    $graph = Invoke-Az rest --method post --url $script:GraphUrl --body "@$tmp" --headers 'Content-Type=application/json' -o json
  } finally { Remove-Item -Force $tmp -ErrorAction SilentlyContinue }
  if (-not $graph.Ok) { return }
  $rows = @(($graph.Out | ConvertFrom-Json).data)
  $servers = @($rows | Where-Object { $_.type -eq 'microsoft.sql/servers' })
  $sql = $servers | Where-Object { $_.name -eq $server } | Select-Object -First 1
  if (-not $sql -and $servers.Count -eq 1) { $sql = $servers[0] }
  if (-not $sql) { return }

  $Plan.Confirmed = "confirmed in Azure (Reader as $Principal)"
  $rgName = Get-RgFromId $sql.id
  Set-Discovered $Plan 'CLOUD_AZURE_SUBSCRIPTION_ID' $sql.subscriptionId 'azure' -OverConvention
  Set-Discovered $Plan 'CLOUD_AZURE_RESOURCE_GROUP' $rgName 'azure' -OverConvention
  Set-Discovered $Plan 'CLOUD_SQL_SERVER' $(if ($sql.fqdn) { $sql.fqdn } else { "$($sql.name).database.windows.net" }) 'azure' -OverConvention

  $tagged = @($rows | Where-Object { $_.type -like 'microsoft.compute/*' -and (Get-Tag $_.tags 'SiteName') -and (Get-RgFromId $_.id) -eq $rgName })
  if (-not $tagged) { $tagged = @($rows | Where-Object { $_.type -like 'microsoft.compute/*' -and (Get-Tag $_.tags 'SiteName') }) }
  $tags = if ($tagged) { $tagged[0].tags } else { $null }
  $tagSource = if ($tagged) { "azure tags on $($tagged[0].name)" } else { '' }

  $dbs = @($rows | Where-Object { $_.type -eq 'microsoft.sql/servers/databases' -and $_.id -match "(?i)/servers/$([regex]::Escape($sql.name))/databases/" } | ForEach-Object { ($_.name -split '/')[-1] })
  foreach ($pair in @(@('CLOUD_FRAMEWORK_DATABASE_SCHEMA', 'framework_database_schema', 'framework'), @('CLOUD_DATASOURCES_DATABASE_SCHEMA', 'ais_datasources_database_schema', 'datasources'))) {
    $tag = Get-Tag $tags $pair[1]
    if ($tag) { Set-Discovered $Plan $pair[0] $tag $tagSource -OverConvention; continue }
    $match = @($dbs | Where-Object { $_ -match "(?i)-$($pair[2])$" })
    if ($match.Count -eq 1) { Set-Discovered $Plan $pair[0] $match[0] 'azure' -OverConvention }
  }
  $tagAccount = Get-Tag $tags 'ais_storage_account'
  if ($tagAccount) { Set-Discovered $Plan 'CLOUD_STORAGE_ACCOUNT_NAME' $tagAccount $tagSource -OverConvention }
  else { $acct = @($rows | Where-Object { $_.type -eq 'microsoft.storage/storageaccounts' -and (Get-RgFromId $_.id) -eq $rgName -and $_.name -like 'sgds*' }); if ($acct.Count -eq 1) { Set-Discovered $Plan 'CLOUD_STORAGE_ACCOUNT_NAME' $acct[0].name 'azure' -OverConvention } }

  $site = Get-Tag $tags 'SiteName'
  if ($site) {
    Set-Discovered $Plan 'CLOUD_SITE_NAME' $site $tagSource -OverConvention
    if ($site -notmatch '(?i)\.onestreamtest\.com-[a-z]+\d+$') {
      $Plan.Refusal = "$($Plan.SourceEnv)'s SiteName tag in Azure is $site, which is not an internal onestreamtest.com site, so it may be a customer environment. Kyber pulls only from QA environments; ask the user"
    } elseif ($Plan.QaBy -notmatch 'kind: qa') { $Plan.QaBy = "SiteName tag $site (internal onestreamtest.com)" }
  }
}

function Read-VaultCandidate($Candidate, [switch]$Probe) {
  $got = @{}
  foreach ($k in $script:SecretKeys) {
    $name = $Candidate.Secrets[$k]
    $query = if ($Probe) { 'id' } else { 'value' }
    $r = Invoke-Az keyvault secret show --vault-name $Candidate.Vault --name $name --query $query -o tsv
    if ($r.Ok) { $got[$k] = $r.Out; continue }
    $e = "$($r.Err) $($r.Out)"
    $outcome = [pscustomobject]@{ Vault = $Candidate.Vault; Secret = $name; Kind = 'unreachable'; Scope = ''; ObjectId = '' }
    if ($e -match "(?i)oid=([0-9a-f-]{36})") { $outcome.ObjectId = $Matches[1] }
    if ($e -match '(?i)ForbiddenByFirewall|Client address is not authorized') { $outcome.Kind = 'firewall' }
    elseif ($e -match '(?i)ForbiddenByRbac|Caller is not authorized') {
      $outcome.Kind = 'rbac'
      if ($e -match "(?i)Resource: '([^']+)'") { $outcome.Scope = ($Matches[1] -replace '(?i)/secrets/.*$', '' -replace '(?i)/resourcegroups/', '/resourceGroups/' -replace '(?i)/providers/microsoft\.keyvault/vaults/', '/providers/Microsoft.KeyVault/vaults/') }
    }
    elseif ($e -match '(?i)does not have secrets get permission|access polic') { $outcome.Kind = 'policy' }
    elseif ($e -match '(?i)forbidden|403|AuthorizationFailed') { $outcome.Kind = 'rbac' }
    elseif ($e -match '(?i)SecretNotFound') { $outcome.Kind = 'nosecret' }
    return $outcome
  }
  $got
}

function Resolve-FromVault($Plan, [string]$Principal, [string]$Assignee, [switch]$Probe) {
  $candidates = New-Object System.Collections.Generic.List[object]
  if ($Plan.Entry -and $Plan.Entry.vault -and $Plan.Entry.secrets) {
    $candidates.Add(@{ Vault = $Plan.Entry.vault; Secrets = @{ CLOUD_SQL_USER = $Plan.Entry.secrets.CLOUD_SQL_USER; CLOUD_SQL_PASSWORD = $Plan.Entry.secrets.CLOUD_SQL_PASSWORD } })
  }
  if ($Plan.Env) {
    foreach ($c in @(@{ Vault = "kv-cs-$($Plan.Env)-$($Plan.Instance)"; Secrets = @{ CLOUD_SQL_USER = 'XPERIFLOW-SQL-USER'; CLOUD_SQL_PASSWORD = 'XPERIFLOW-SQL-PASSWORD' } },
                     @{ Vault = "kv$($Plan.Env)"; Secrets = @{ CLOUD_SQL_USER = 'PRD1SQLUser'; CLOUD_SQL_PASSWORD = 'PRD1SQLPassword' } })) {
      if (-not ($candidates | Where-Object { $_.Vault -eq $c.Vault })) { $candidates.Add($c) }
    }
  }
  if (-not $candidates.Count) { $Plan.Fails.Add(@('key vault', "no vault to read the SQL login from: set CLOUD_SQL_USER and CLOUD_SQL_PASSWORD in the Cursor environment, or add vault and secrets to $($Plan.SourceEnv)'s entry")); return }
  $outcomes = @()
  foreach ($c in $candidates) {
    $r = Read-VaultCandidate $c -Probe:$Probe
    if ($r -is [hashtable]) {
      foreach ($k in $script:SecretKeys) {
        if (-not $Plan.Values.Contains($k)) {
          $Plan.Values[$k] = if ($Probe) { "<from $($c.Vault)>" } else { $r[$k] }
          $Plan.Sources[$k] = "vault $($c.Vault)"
        }
      }
      $Plan.Vault = $c.Vault
      $Plan.Oks.Add(@("key vault $($c.Vault)", "$Principal already has read access to $($c.Secrets.CLOUD_SQL_USER) and $($c.Secrets.CLOUD_SQL_PASSWORD) (values not shown); no admin action needed"))
      return
    }
    $outcomes += $r
  }
  $said = @{ rbac = '403 ForbiddenByRbac, no role'; policy = '403, no access policy'; firewall = '403 ForbiddenByFirewall, IP not allowed'; nosecret = 'no secret'; unreachable = 'no such vault or no network' }
  $tried = ($outcomes | ForEach-Object { "$($_.Vault): $($said[$_.Kind])$(if ($_.Kind -eq 'nosecret') { " $($_.Secret)" })" }) -join '; '
  $fix = "set CLOUD_SQL_USER and CLOUD_SQL_PASSWORD as one Cursor secret pair for $($Plan.SourceEnv), or sign in as a human who can read the vault (az login --use-device-code, then run with -HumanLogin)"
  $denied = $outcomes | Where-Object { $_.Kind -in 'rbac', 'policy' } | Select-Object -First 1
  if ($denied -and $denied.Kind -eq 'rbac') {
    $scope = if ($denied.Scope) { $denied.Scope } else { "`$(az keyvault show --name $($denied.Vault) --query id -o tsv)" }
    $Plan.Fails.Add(@("key vault $($denied.Vault)", "403 ForbiddenByRbac reading $($denied.Secret): the network let it through, but $Principal has no role on $($denied.Vault) (an Azure RBAC vault). $fix; or an Owner or User Access Administrator (the AIS cloud team; Contributor-level rights can't assign roles) grants Key Vault Secrets User: $(Get-GrantCommand 'Key Vault Secrets User' $Assignee $scope) (tried: $tried; README.md, Cloud agents: network and roles)"))
  } elseif ($denied) {
    $who = if ($denied.ObjectId) { "--object-id $($denied.ObjectId)" } else { "--object-id <object id of $Assignee>" }
    $Plan.Fails.Add(@("key vault $($denied.Vault)", "403 reading $($denied.Secret): $Principal has no secret Get permission on $($denied.Vault) (an access-policy vault). $fix; or an admin grants secret Get: az keyvault set-policy --name $($denied.Vault) $who --secret-permissions get (tried: $tried; README.md, SQL login)"))
  } elseif ($outcomes | Where-Object Kind -eq 'firewall') {
    $blocked = $outcomes | Where-Object Kind -eq 'firewall' | Select-Object -First 1
    $Plan.Fails.Add(@("key vault $($blocked.Vault)", "403 ForbiddenByFirewall reading $($blocked.Secret): $($blocked.Vault)'s firewall doesn't allow this machine's egress IP (see the egress line). An admin with Contributor on the vault adds the IP's Cursor range to its firewall, or rerun from an allowlisted range; or $fix (tried: $tried; README.md, Cloud agents: network and roles)"))
  } elseif ($outcomes | Where-Object Kind -eq 'nosecret') {
    $first = $outcomes | Where-Object Kind -eq 'nosecret' | Select-Object -First 1
    $Plan.Fails.Add(@("key vault $($first.Vault)", "$($first.Vault) has no secret $($first.Secret) (tried: $tried); fix the secret names in environments.json, or $fix"))
  } else {
    $Plan.Fails.Add(@('key vault', "cannot reach any vault for the SQL login (tried: $tried): wrong names, or no network. Add vault and secrets to $($Plan.SourceEnv)'s entry in environments.json, or $fix"))
  }
}

function Complete-CloudPullPlan {
  <# Non-secret values from conventions confirmed by DNS, then an optional Azure override, then the SQL login from
     Key Vault. -Probe reads secret ids, not values. #>
  param([Parameter(Mandatory)]$Plan, [Parameter(Mandatory)][string]$Principal, [Parameter(Mandatory)][string]$Assignee, [switch]$Probe)
  if ($Plan.Refusal) { return $Plan }
  if ((Get-MissingValueKeys $Plan) -or -not $Plan.QaBy) {
    Resolve-FromConventions $Plan
    if ($Plan.Fails.Count) { return $Plan }
    Resolve-FromAzureUpgrade $Plan $Principal
    if ($Plan.Refusal) { return $Plan }
  }
  if (-not $Plan.QaBy) {
    $Plan.Refusal = "$($Plan.SourceEnv) has no entry in environments.json and nothing confirms it is a QA environment (no onestreamtest.com DNS, no SiteName tag). Ask the user; an admin can add it with kind: qa (README.md, environments.json: optional hints)"
    return $Plan
  }
  if (Test-SecretsMissing $Plan) { Resolve-FromVault $Plan $Principal $Assignee -Probe:$Probe }
  $Plan
}

function Get-SourceSummary($Plan) {
  $groups = [ordered]@{}
  foreach ($k in $Plan.Values.Keys) {
    $s = $Plan.Sources[$k] -replace '^azure tags on .*', 'azure tags'
    if (-not $groups.Contains($s)) { $groups[$s] = @() }
    $groups[$s] += $k
  }
  $label = @{ environment = "from this machine's environment"; map = 'from environments.json'; convention = 'by naming convention'; azure = 'confirmed in Azure'; 'azure tags' = 'from VM tags in Azure'; 'azure (only visible subscription)' = 'the principal''s only subscription' }
  ($groups.Keys | ForEach-Object { $l = if ($label[$_]) { $label[$_] } else { "from $_" }; "$l`: $($groups[$_] -join ', ')" }) -join '; '
}

function Get-CloudStorageSasVar([string]$SourceEnv) { 'CLOUD_STORAGE_SAS_' + ($SourceEnv.ToUpper() -replace '[^A-Z0-9]', '_') }

function Get-CloudStorageSas([string]$SourceEnv) { "$([Environment]::GetEnvironmentVariable((Get-CloudStorageSasVar $SourceEnv)))".Trim().TrimStart('?') }

function Get-CloudStorageSasSecretName([string]$SourceEnv) { 'CLOUD-STORAGE-SAS-' + ($SourceEnv.ToUpper() -replace '[^A-Z0-9]', '-') }

function Resolve-CloudStorageSas {
  <# The environment's storage SAS: CLOUD_STORAGE_SAS_<ENV> first, then with -Vault the secret CLOUD-STORAGE-SAS-<ENV>
     in kvaisqa2 under the current az login (-IdOnly only checks it exists), else none, so azcopy uses OAuth.
     Returns Sas, Source and Note (why the vault gave nothing); the value is never put in Source or Note. #>
  param([Parameter(Mandatory)][string]$SourceEnv, [switch]$Vault, [switch]$IdOnly)
  $fromEnv = Get-CloudStorageSas $SourceEnv
  if ($fromEnv) { return [pscustomobject]@{ Sas = $fromEnv; Source = (Get-CloudStorageSasVar $SourceEnv); Note = '' } }
  $none = [pscustomobject]@{ Sas = ''; Source = ''; Note = '' }
  if (-not $Vault) { return $none }
  $name = Get-CloudStorageSasSecretName $SourceEnv
  $r = Invoke-Az keyvault secret show --vault-name $script:SasVault --name $name --query $(if ($IdOnly) { 'id' } else { 'value' }) -o tsv
  if ($r.Ok -and $r.Out) { return [pscustomobject]@{ Sas = $(if ($IdOnly) { '<in vault>' } else { $r.Out.Trim().TrimStart('?') }); Source = "$script:SasVault/$name"; Note = '' } }
  $e = "$($r.Err)"
  $none.Note = switch -Regex ($e) {
    'SecretNotFound' { "no secret $name in $script:SasVault"; break }
    'ForbiddenByFirewall|Client address is not authorized' { "403 ForbiddenByFirewall reading $name from ${script:SasVault}: its firewall doesn't allow this machine's egress IP (see the egress line)"; break }
    '(?i)forbidden|403|not authorized|secrets get permission' { "403 reading $name from ${script:SasVault}: this identity has no secret Get there (an access-policy vault; an admin runs az keyvault set-policy --name $script:SasVault --object-id <object id> --secret-permissions get)"; break }
    default { "can't read $name from $script:SasVault ($(("$e" -split "`n")[0]))" }
  }
  $none
}

function Get-StorageFix([string]$Code, [string]$Account, [string]$Who) {
  if ($Who -eq 'the SAS' -and $Code -eq 'AuthorizationPermissionMismatch') { return "403 AuthorizationPermissionMismatch: the SAS doesn't grant read and list on $Account; ask its owner for one with sp=rl" }
  switch -Regex ($Code) {
    'AuthorizationPermissionMismatch' { return "403 AuthorizationPermissionMismatch: the network let it through, but $Who has no data role on $Account. An Owner or User Access Administrator (the AIS cloud team; Contributor-level rights can't assign roles) grants Storage Blob Data Reader: $(Get-GrantCommand 'Storage Blob Data Reader' $Who "`$(az storage account show --name $Account --query id -o tsv)"). Or set a read/list SAS as CLOUD_STORAGE_SAS_<ENV>" }
    'AuthorizationFailure' { return "403 AuthorizationFailure: $Account's network rules block this machine's egress IP (see the egress line). An admin with Contributor on the resource group adds the IP's Cursor range to the account's firewall, or rerun from an allowlisted range" }
    'AuthenticationFailed' { return "403 AuthenticationFailed: $Account rejected the SAS (another account's token, a bad signature, or expired); ask its owner for a new read/list SAS" }
    'AuthorizationResourceTypeMismatch|AuthorizationServiceMismatch|AuthorizationPermissionMismatchSas' { return "403 ${Code}: the SAS doesn't cover listing $Account's containers (it needs service b, resource types s, c and o, permissions r and l)" }
    'unreachable' { return "can't reach $Account.blob.core.windows.net (DNS or network)" }
    default { return "$Account refused the call ($Code)" }
  }
}

function Invoke-BlobProbe([string]$Url) {
  <# One container-list call. Returns 'ok' or the storage error code. Tests set STUB_BLOB_PROBE. #>
  if ($env:STUB_BLOB_PROBE) { return $env:STUB_BLOB_PROBE }
  try { $r = Invoke-WebRequest -Uri $Url -SkipHttpErrorCheck -TimeoutSec 20 -ErrorAction Stop } catch { return 'unreachable' }
  if ($r.StatusCode -eq 200) { return 'ok' }
  if ("$($r.Content)" -match '<Code>([^<]+)</Code>') { return $Matches[1] }
  "HTTP $($r.StatusCode)"
}

function Test-CloudStorageSas {
  <# A resolved SAS (Resolve-CloudStorageSas): its shape (sig, read and list, expiry) and, online, one container-list
     call with an account SAS. Returns one @(level, what, detail) row naming only its Source, never the token. #>
  param([Parameter(Mandatory)][string]$Sas, [Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Account, [switch]$Offline)
  $q = @{}
  foreach ($pair in $Sas -split '&') { $k, $v = $pair -split '=', 2; if ($k) { $q[$k] = [uri]::UnescapeDataString("$v") } }
  if (-not $q.sig) { return , @('FAIL', 'storage sas', "$Source is not a SAS token (no sig=); it must hold only the query string of a SAS for $Account, not a URL or a key") }
  if ("$($q.sp)" -notmatch 'r' -or "$($q.sp)" -notmatch 'l') { return , @('FAIL', 'storage sas', "$Source lacks read and list (sp=$($q.sp)); azcopy needs both to copy a container") }
  $expiry = [datetime]::MinValue
  if ($q.se -and [datetime]::TryParse($q.se, [cultureinfo]::InvariantCulture, [Globalization.DateTimeStyles]'AdjustToUniversal, AssumeUniversal', [ref]$expiry) -and $expiry -lt [datetime]::UtcNow) {
    return , @('FAIL', 'storage sas', "$Source expired at $($q.se) UTC; ask $Account's owner for a new read/list SAS")
  }
  $until = if ($q.se) { ", valid until $($q.se) UTC" } else { '' }
  if ($Offline) { return , @('OK', 'storage sas', "$Source is a read/list SAS$until (not probed: -Offline)") }
  if (-not $q.srt) { return , @('OK', 'storage sas', "$Source is a container-scoped read/list SAS$until (value not shown); it can't list containers, so cloud_storage_copy.ps1 is its first real use") }
  $code = Invoke-BlobProbe "https://$Account.blob.core.windows.net/?comp=list&maxresults=1&$Sas"
  if ($code -eq 'ok') { return , @('OK', 'storage sas', "$Source lists $Account's containers$until (value not shown)") }
  , @('FAIL', 'storage sas', "$Source on ${Account}: $(Get-StorageFix $code $Account 'the SAS')")
}

function Test-CloudStorageOAuth([string]$Account, [string]$Who) {
  <# One container-list call as the signed-in identity (az --auth-mode login), the way azcopy's AZCLI fallback reads. #>
  $r = Invoke-Az storage container list --account-name $Account --auth-mode login --num-results 1 --query '[].name' -o tsv
  if ($r.Ok) { return , @('OK', 'storage access', "$Who can list $Account's containers with its own login (azcopy's OAuth fallback works)") }
  $e = "$($r.Err) $($r.Out)"
  $code = if ($e -match 'ErrorCode:\s*(\w+)') { $Matches[1] } elseif ($e -match '(AuthorizationPermissionMismatch|AuthorizationFailure|AuthenticationFailed)') { $Matches[1] } elseif ($e -match '(?i)getaddrinfo|resolve|Name or service not known') { 'unreachable' } else { ($e -split "`n")[0] }
  , @('WARN', 'storage access', "$Who can't list $Account's containers: $(Get-StorageFix $code $Account $Who). Pull with --copy-via-caller-vm meanwhile (README.md, Cloud agents: network and roles)")
}

function Connect-CloudPullAzure {
  <# Signs in the service principal from AZURE_CLIENT_ID/SECRET/TENANT_ID when all three are set, else uses the
     existing az login. -HumanLogin prefers an existing (human) az login even when the service principal secrets
     are set, so Ben's own az login --use-device-code can read a vault the service principal can't. #>
  param([switch]$OnlyIfSignedOut, [switch]$HumanLogin)
  if (-not (Get-Command az -ErrorAction SilentlyContinue)) { return [pscustomobject]@{ Error = 'az is not on PATH; install the Azure CLI (winget install Microsoft.AzureCLI)' } }
  $current = (Invoke-Az account show --query user.name -o tsv).Out
  if ($HumanLogin) {
    if (-not $current) { return [pscustomobject]@{ Error = '-HumanLogin needs an az login already in place: run az login --use-device-code as the human who can read the vault, then run again' } }
    return [pscustomobject]@{ Error = ''; Principal = $current; Assignee = $current; SignedInHere = $false } # pragma: allowlist secret
  }
  $sp = $env:AZURE_CLIENT_ID -and $env:AZURE_CLIENT_SECRET -and $env:AZURE_TENANT_ID
  if ($sp -and -not ($OnlyIfSignedOut -and $current)) {
    $r = Invoke-Az login --service-principal --username $env:AZURE_CLIENT_ID --password $env:AZURE_CLIENT_SECRET --tenant $env:AZURE_TENANT_ID --allow-no-subscriptions --output none
    if (-not $r.Ok) {
      if ("$($r.Err)" -match 'AADSTS(7000215|7000222)') {
        $why = if ($Matches[1] -eq '7000215') { 'invalid client secret' } else { 'expired client secret' }
        return [pscustomobject]@{ Error = "the cloud-agent (team) secret AZURE_CLIENT_SECRET is stale: Entra ID refused the service principal with AADSTS$($Matches[1]) ($why). Update the team AZURE_CLIENT_SECRET in Cursor Settings > Cloud Agents > Secrets to the service principal's current client secret value (not its secret ID), then start a new agent. Not retried: the same secret fails the same way" }
      }
      $said = (($r.Err -split "`n")[0]) -replace [regex]::Escape($env:AZURE_CLIENT_SECRET), '***'
      return [pscustomobject]@{ Error = "the service principal AZURE_CLIENT_ID could not sign in to tenant AZURE_TENANT_ID; check the three AZURE_* secrets (az said: $said)" }
    }
    return [pscustomobject]@{ Error = ''; Principal = "service principal $env:AZURE_CLIENT_ID"; Assignee = $env:AZURE_CLIENT_ID; SignedInHere = $true } # pragma: allowlist secret
  }
  if (-not $current) { return [pscustomobject]@{ Error = 'not signed in, and AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID are not all set. Run az login (or az login --use-device-code), or set the service principal secrets' } }
  [pscustomobject]@{ Error = ''; Principal = $current; Assignee = $current; SignedInHere = $false } # pragma: allowlist secret
}

function Get-ShadowedLocalSettings([string]$EnvFile) {
  # The pull's session reads these from the process first and .env only for what is unset, while the import reads .env
  $shadowed = [ordered]@{}
  if (-not (Test-Path $EnvFile)) { return $shadowed }
  foreach ($line in Get-Content $EnvFile) {
    if ($line -notmatch '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') { continue }
    $key = $Matches[1]; $value = $Matches[2].Trim('"', "'")
    if ($key -notmatch '_DATABASE_(RESOURCE|SCHEMA)$' -and $key -notin 'AZURE_STORAGE_CONNECTION_STRING', 'SITE_NAME') { continue }
    $current = [Environment]::GetEnvironmentVariable($key)
    if ($value -and $current -and $current -ne $value) { $shadowed[$key] = $value }
  }
  $shadowed
}

Export-ModuleMember -Function Find-KyberSqlPackage, Get-ShadowedLocalSettings, Get-CloudPullKeys, Get-CloudPullPlan, Complete-CloudPullPlan, Test-PlanNeedsAzure, Get-MissingValueKeys, Test-SecretsMissing, Get-SourceSummary, Connect-CloudPullAzure, Invoke-Az, Resolve-CloudHost, Get-CloudStorageSasVar, Get-CloudStorageSas, Get-CloudStorageSasSecretName, Resolve-CloudStorageSas, Test-CloudStorageSas, Test-CloudStorageOAuth, Get-StorageFix
