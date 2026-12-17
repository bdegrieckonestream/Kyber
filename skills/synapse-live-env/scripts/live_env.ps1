<#
.SYNOPSIS
  Point a local Synapse checkout at an internal environment's live XperiFlow backend and OIS, and put it back after.

.DESCRIPTION
  check     Read-only. The entry in ..\live-environments.json (kind qa), the backend's welcome page, the OIS well-known,
            the OIS client and the local redirect, where the OIS client secret will come from (vault access is checked
            for existence only), and the Synapse checkout. -Offline skips the network and Azure.
  setup     Writes <synapse>\.env.local (the original is kept in <synapse>\.env.kyber-live\ and put back by restore)
            and the application mapping: <synapse>\.env.kyber-live\mapping.json through SYNAPSE_LOCAL_MAPPING_PATH, or
            on an older branch an entry in dev-fixtures\application-backend-mapping.json (backed up first). The OIS
            client secret comes from OIS_CLIENT_SECRET_<KEY> in the environment first (a Cursor secret), else from the
            entry's vault with `az keyvault secret show` (a service principal from AZURE_CLIENT_ID, AZURE_CLIENT_SECRET
            and AZURE_TENANT_ID when all three are set and no az login is in place, else the az login).
  sign-in   Opens Synapse in a visible Chromium (the VM desktop, or the developer's screen) for a person to sign in, or
            signs in a native OIS test account from LIVE_ENV_USERNAME_<KEY> / LIVE_ENV_PASSWORD_<KEY>. Saves the
            session to <synapse>\.env.kyber-live\storage-state.json without the synapse-application cookie.
  discover  After sign-in: asks the platform (Authentication/Logon, Application/OpenApplication) for the user's
            applications and the application's AppUniqueID with Synapse's own code, and writes it into the mapping.
  start     Starts `next dev --experimental-https` on the port, with every variable .env.local sets removed from the
            process first (a Cursor VM injects OIS_*, BACKEND_URL, NEXTAUTH_URL and AZURE_STORAGE_*, which beat .env.local).
  restore   Puts back the original .env.local and mapping fixture and deletes <synapse>\.env.kyber-live (session included).
  Never prints a secret. Exits 1 on any failure, with the reason and the fix.

.EXAMPLE
  & <skill>\scripts\live_env.ps1 setup   -Synapse C:\dev\repos\ai-xperiflow\synapse -Environment aistage-ais1
  & <skill>\scripts\live_env.ps1 restore -Synapse C:\dev\repos\ai-xperiflow\synapse
#>
param(
  [Parameter(Mandatory = $true, Position = 0)][ValidateSet('check', 'setup', 'sign-in', 'discover', 'start', 'restore')][string]$Action,  # pragma: allowlist secret
  [Parameter(Mandatory = $true)][string]$Synapse,  # pragma: allowlist secret
  [string]$Environment,
  [int]$Port = 3000,
  [string]$Map = (Join-Path $PSScriptRoot '../live-environments.json'),
  [switch]$Offline
)
$ErrorActionPreference = 'Continue'
$marker = '# Written by Kyber synapse-live-env (live_env setup). Restore the original with live_env restore. Do not edit.'
$stateDir = Join-Path $Synapse '.env.kyber-live'
$statePath = Join-Path $stateDir 'state.json'
$envLocal = Join-Path $Synapse '.env.local'
$fixture = Join-Path $Synapse 'dev-fixtures/application-backend-mapping.json'
$mappingStore = Join-Path $Synapse 'src/lib/storage/local-mapping-store.ts'
$script:failed = $false  # pragma: allowlist secret
Import-Module (Join-Path $PSScriptRoot '../../xpf-cloud-pull/scripts/CursorEgress.psm1') -Force

function Report([string]$Level, [string]$What, [string]$Detail) { Write-Output ('{0,-4}  {1,-20} {2}' -f $Level, $What, $Detail); if ($Level -eq 'FAIL') { $script:failed = $true } }  # pragma: allowlist secret
function Stop([string]$What, [string]$Detail) { Report FAIL $What $Detail; exit 1 }
function WriteUtf8([string]$Path, [string]$Text) { [IO.File]::WriteAllText($Path, $Text, [Text.UTF8Encoding]::new($false)) }  # pragma: allowlist secret
function Private([string]$Path) { if ($IsWindows -or $env:OS -eq 'Windows_NT') { & icacls $Path /inheritance:r /grant:r "$($env:USERNAME):(F)" *> $null } else { & chmod 600 $Path } }
function SecretVar([string]$Key) { 'OIS_CLIENT_SECRET_' + ($Key.ToUpper() -replace '[^A-Z0-9]', '_') }
function Fwd([string]$Path) { ([IO.Path]::GetFullPath($Path)) -replace '\\', '/' }

function Resolve-Entry([string]$Key) {
  if (-not $Key) { Stop 'environment' "-Environment is required for $Action" }
  if (-not (Test-Path $Map)) { Stop 'environments map' "no $Map" }
  $doc = Get-Content $Map -Raw | ConvertFrom-Json
  $entry = $doc.environments.$Key
  if (-not $entry) { Stop 'environment' "$Key has no entry in $Map. Take the environment from the ticket and ask the user; never guess. Adding one: SKILL.md, Adding an environment" }
  if ($entry.kind -ne 'qa') { Stop 'environment' "$Key is not marked kind: qa in $Map. Kyber points Synapse only at QA or internal environments; ask the user" } # pragma: allowlist secret
  if (-not $entry.site -or -not $entry.instance) { Stop 'environment' "$Key needs site and instance in $Map" }
  $vars = @{ site = $entry.site; instance = $entry.instance; siteName = ($entry.site -split '\.')[0]; KEY = ($Key.ToUpper() -replace '[^A-Z0-9]', '-') }
  $r = [ordered]@{ key = $Key }
  foreach ($f in 'siteOrigin', 'backendUrl', 'oisWellKnown', 'oisClientId', 'oisScopes', 'copyVault', 'copySecret', 'vault', 'secret', 'application', 'appUniqueId') {
    $v = if ($entry.PSObject.Properties.Name -contains $f) { $entry.$f } else { $doc.defaults.$f }
    if ($v -is [string]) { foreach ($n in $vars.Keys) { $v = $v.Replace("{$n}", $vars[$n]) } }
    $r[$f] = $v
  }
  $r.backendUrl = "$($r.backendUrl)".TrimEnd('/')
  $r.todo = $entry.todo
  return [pscustomobject]$r
}

function Test-Checkout {
  if (-not (Test-Path (Join-Path $Synapse 'package.json'))) { Stop 'synapse checkout' "no package.json under $Synapse" }
  if (-not (Test-Path $mappingStore)) { Stop 'synapse checkout' "no src/lib/storage/local-mapping-store.ts under $Synapse; not a Synapse checkout, or a branch too old for a local mapping" }
}
function MappingStyle { if ((Get-Content $mappingStore -Raw) -match 'SYNAPSE_LOCAL_MAPPING_PATH') { 'path' } else { 'fixture' } }
function Read-State { if (Test-Path $statePath) { Get-Content $statePath -Raw | ConvertFrom-Json } else { $null } }
function WrittenByUs { (Test-Path $envLocal) -and ((Get-Content $envLocal -TotalCount 1) -eq $marker) }

function Get-Http([string]$Url) {
  try { Invoke-WebRequest -Uri $Url -MaximumRedirection 0 -SkipHttpErrorCheck -TimeoutSec 30 -ErrorAction Stop } catch { $null }
}

function Use-Az([object]$E) {
  if (-not (Get-Command az -ErrorAction SilentlyContinue)) { return @{ ok = $false; why = 'az is not on PATH; install the Azure CLI, or set the secret variable' } }  # pragma: allowlist secret
  $who = & az account show --query user.name -o tsv 2>$null
  $signedInSp = $false  # pragma: allowlist secret
  if (-not $who) {
    if ($env:AZURE_CLIENT_ID -and $env:AZURE_CLIENT_SECRET -and $env:AZURE_TENANT_ID) {
      & az login --service-principal --username $env:AZURE_CLIENT_ID --password $env:AZURE_CLIENT_SECRET --tenant $env:AZURE_TENANT_ID --allow-no-subscriptions --output none *> $null
      if ($LASTEXITCODE -ne 0) { return @{ ok = $false; why = 'the service principal in AZURE_CLIENT_ID could not sign in; check the three AZURE_* secrets' } }  # pragma: allowlist secret
      $who = "service principal $env:AZURE_CLIENT_ID"; $signedInSp = $true  # pragma: allowlist secret
    } else { return @{ ok = $false; why = 'not signed in to Azure (az login), and AZURE_CLIENT_ID, AZURE_CLIENT_SECRET and AZURE_TENANT_ID are not all set' } }  # pragma: allowlist secret
  }
  return @{ ok = $true; who = $who; sp = $signedInSp }  # pragma: allowlist secret
}
function Close-Az($Session) { if ($Session.sp) { & az logout --username $env:AZURE_CLIENT_ID *> $null } }
function VaultError([string]$Err, [object]$E, [string]$Who) {
  $primary = "Set $(SecretVar $E.key) as a Cursor secret (the primary path)"
  if ($Err -match '(?i)ForbiddenByFirewall|Client address is not authorized') { return "403 ForbiddenByFirewall on $($E.vault): its firewall doesn't allow this machine's egress IP (see the egress line). $primary; or an admin with Contributor on the vault adds the IP's Cursor range, or rerun from an allowlisted range" }
  if ($Err -match '(?i)secrets get permission|access polic') { return "403 on $($E.secret) in $($E.vault): $Who has no access policy with secret get there. $primary; or an admin with Contributor on the vault runs az keyvault set-policy --name $($E.vault) --object-id <object id> --secret-permissions get" }
  if ($Err -match '(?i)forbidden|403|not authorized|AuthorizationFailed|AccessDenied') { return "403 ForbiddenByRbac on $($E.secret) in $($E.vault): the network let it through, but $Who has no role there. $primary; or an Owner or User Access Administrator (the AIS cloud team; Contributor-level rights can't assign roles) grants $Who Key Vault Secrets User on $($E.vault), scoped to the secret $($E.secret)" }
  if ($Err -match '(?i)SecretNotFound') { return "$($E.vault) has no secret $($E.secret); fix the entry in $Map or ask an admin" }
  if ($Err -match '(?i)VaultNotFound|could not be found|getaddrinfo|name or service not known|resolve') { return "cannot reach vault $($E.vault) (wrong name in $Map, or no network)" }
  return "az keyvault secret show failed for $($E.secret) in $($E.vault)"
}

function Get-SecretCandidates([object]$E) {
  $seen = @{}
  foreach ($c in @(@{ vault = $E.copyVault; secret = $E.copySecret }, @{ vault = $E.vault; secret = $E.secret })) {
    if ($c.vault -and $c.secret -and -not $seen["$($c.vault)/$($c.secret)"]) { $seen["$($c.vault)/$($c.secret)"] = 1; [pscustomobject]@{ key = $E.key; vault = $c.vault; secret = $c.secret } }
  }
}
function Read-OisSecret([object]$E, [object]$Az, [switch]$IdOnly) {
  <# The OIS client secret's vault fallbacks in order: the kvaisqa2 copy, then the environment's own vault. #>
  $why = @()
  foreach ($c in Get-SecretCandidates $E) {
    $out = & az keyvault secret show --vault-name $c.vault --name $c.secret --query $(if ($IdOnly) { 'id' } else { 'value' }) -o tsv 2>&1
    if ($LASTEXITCODE -eq 0) { return @{ ok = $true; value = "$out".Trim(); source = "$($c.vault)/$($c.secret)" } }  # pragma: allowlist secret
    $why += VaultError "$out" $c $Az.who
  }
  @{ ok = $false; why = ($why -join ' Then: ') }  # pragma: allowlist secret
}
function Get-FallbackNames([object]$E) { (Get-SecretCandidates $E | ForEach-Object { "$($_.secret) in $($_.vault)" }) -join ', then ' }

$nodeHint = 'put a Node 24 install first on PATH (nvm: ~/.nvm/versions/node/v24.*/bin; Windows: C:\Program Files\nodejs, ahead of a cloud VM''s C:\exec-daemon)'
function Get-Node {
  $n = Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $n) { return $null }
  $v = "$(& $n.Source --version 2>$null)".Trim()
  [pscustomobject]@{ Path = $n.Source; Version = $v; Major = $(if ($v -match '^v?(\d+)\.') { [int]$Matches[1] } else { 0 }) }
}

function Invoke-Check {
  $e = Resolve-Entry $Environment
  Report OK 'environment' "$($e.key): backend $($e.backendUrl), application $($e.application)"
  $node = Get-Node
  if (-not $node) { Report WARN 'node' "not on PATH; start needs Node 24: $nodeHint" }
  elseif ($node.Major -eq 24) { Report OK 'node' "$($node.Version) at $($node.Path)" }
  else { Report WARN 'node' "$($node.Version) at $($node.Path); start needs Node 24 (Synapse's engines): $nodeHint" }
  Test-Checkout
  Report OK 'synapse checkout' "$Synapse (mapping via $(if ((MappingStyle) -eq 'path') { 'SYNAPSE_LOCAL_MAPPING_PATH' } else { 'dev-fixtures/application-backend-mapping.json, older branch' }))"
  if (-not (Test-Path (Join-Path $Synapse 'node_modules'))) { Report WARN 'node_modules' "none under $Synapse; run npm ci (needs the @onestack feed in .npmrc) before start" }
  if ($e.appUniqueId) { Report OK 'appUniqueId' 'in the map' } else { Report WARN 'appUniqueId' 'not in the map; run discover after sign-in (chat calls answer 400 or 500 until then)' }
  $var = SecretVar $e.key
  if (-not $Offline) { foreach ($row in (Get-CursorEgressReport)) { Report @row } }
  if ([Environment]::GetEnvironmentVariable($var)) { Report OK 'OIS client secret' "from the Cursor secret $var (the primary path; value not shown)" }
  elseif ($Offline) { Report WARN 'OIS client secret' "$var is not set; set it as a Cursor secret (the primary path). Without it setup falls back to $(Get-FallbackNames $e) (not checked offline)" }
  else {
    $az = Use-Az $e
    if (-not $az.ok) { Report FAIL 'OIS client secret' "$var is not set; set it as a Cursor secret (the primary path). The vault fallback can't be read either: $($az.why)" }
    else {
      $found = Read-OisSecret $e $az -IdOnly
      if ($found.ok) { Report OK 'OIS client secret' "$var is not set, so setup falls back to $($found.source), which $($az.who) can read (value not read)" }
      else { Report FAIL 'OIS client secret' $found.why }
      Close-Az $az
    }
  }
  if ($Offline) { Report OK 'network' 'skipped (-Offline)'; return }
  $r = Get-Http "$($e.backendUrl)/"
  if ($r -and $r.StatusCode -eq 200 -and "$($r.Content)" -match 'Welcome to the XperiFlow Engine') { Report OK 'backend' "$($e.backendUrl)/ answers 200: $("$($r.Content)".Trim())" }
  else { Report FAIL 'backend' "$($e.backendUrl)/ did not answer 200 with the XperiFlow welcome (status $(if ($r) { $r.StatusCode } else { 'none' }))" }
  $r = Get-Http $e.oisWellKnown
  if (-not $r -or $r.StatusCode -ne 200) { Report FAIL 'OIS well-known' "$($e.oisWellKnown) did not answer 200"; return }
  Report OK 'OIS well-known' $e.oisWellKnown
  $authorize = ($r.Content | ConvertFrom-Json).authorization_endpoint
  $redirect = [uri]::EscapeDataString("https://localhost:$Port/api/auth/callback/ois")
  $r = Get-Http "${authorize}?client_id=$([uri]::EscapeDataString($e.oisClientId))&redirect_uri=$redirect&response_type=code&scope=openid&state=kyber&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256"
  $location = if ($r) { "$($r.Headers.Location)" } else { '' }
  if ($location -match '(?i)Account/Login|AccountSearch') { Report OK 'OIS client' "$($e.oisClientId) exists and accepts https://localhost:$Port/api/auth/callback/ois" }
  elseif ($location -match '(?i)/error') { Report FAIL 'OIS client' "OIS refused $($e.oisClientId) with https://localhost:$Port/api/auth/callback/ois (unknown client or redirect not allowed); ask the environment's admin" }
  else { Report WARN 'OIS client' "could not tell from the authorize redirect ($location)" }
}

function Invoke-Setup {
  $e = Resolve-Entry $Environment
  Test-Checkout
  $state = Read-State
  if ((Test-Path $envLocal) -and -not (WrittenByUs) -and $state) { Stop '.env.local' "$envLocal was changed since live_env setup; move it aside or run restore first" }
  $var = SecretVar $e.key
  $secret = [Environment]::GetEnvironmentVariable($var)
  $source = $var
  if (-not $secret) {
    $az = Use-Az $e
    if (-not $az.ok) { Stop 'OIS client secret' "$var is not set; set it as a Cursor secret (the primary path). The vault fallback can't be read either: $($az.why)" }
    $found = Read-OisSecret $e $az
    Close-Az $az
    if (-not $found.ok) { Stop 'OIS client secret' $found.why }
    $secret = $found.value; $source = "$($found.source) as $($az.who)"
  }
  New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
  $style = MappingStyle
  if (-not $state) {
    $hadEnvLocal = Test-Path $envLocal
    if ($hadEnvLocal) { Copy-Item $envLocal (Join-Path $stateDir 'env.local.bak') -Force }
    if ($style -eq 'fixture' -and (Test-Path $fixture)) { Copy-Item $fixture (Join-Path $stateDir 'mapping-fixture.bak') -Force }
    $state = [pscustomobject]@{ hadEnvLocal = $hadEnvLocal; hadFixture = (Test-Path $fixture); authSecret = ([Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))).ToLower() }
  }
  $state | Add-Member -Force NoteProperty env $e.key
  $state | Add-Member -Force NoteProperty port $Port
  $state | Add-Member -Force NoteProperty style $style
  $state | Add-Member -Force NoteProperty siteOrigin $e.siteOrigin
  $state | Add-Member -Force NoteProperty backendUrl $e.backendUrl
  $state | Add-Member -Force NoteProperty application $e.application

  $entry = [ordered]@{ backendUrl = $e.backendUrl }
  if ($e.appUniqueId) { $entry.appUniqueId = $e.appUniqueId }
  if ($style -eq 'path') {
    $mappingPath = Join-Path $stateDir 'mapping.json'
    $doc = [ordered]@{ version = 1; updatedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ'); mappings = [ordered]@{ $e.application = $entry } }
  } else {
    $mappingPath = $fixture
    $base = if (Test-Path (Join-Path $stateDir 'mapping-fixture.bak')) { Get-Content (Join-Path $stateDir 'mapping-fixture.bak') -Raw | ConvertFrom-Json -AsHashtable } else { @{ version = 1; mappings = @{} } }
    $base.updatedAt = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
    $base.mappings[$e.application] = $entry
    $doc = $base
  }
  WriteUtf8 $mappingPath (($doc | ConvertTo-Json -Depth 10) + "`n")
  $state | Add-Member -Force NoteProperty mappingPath (Fwd $mappingPath)
  WriteUtf8 $statePath (($state | ConvertTo-Json -Depth 5) + "`n")
  Private $statePath

  $lines = @(
    $marker,
    "# Environment: $($e.key). OIS client secret from: $source.",
    'USE_DEV_AUTH=false',  # pragma: allowlist secret
    "AUTH_SECRET=$($state.authSecret)",
    "NEXTAUTH_URL=https://localhost:$Port/api/auth",
    'NEXT_PUBLIC_ASSET_PREFIX=',
    "OIS_WELL_KNOWN=$($e.oisWellKnown)",
    "OIS_CLIENT_ID=$($e.oisClientId)",
    "OIS_CLIENT_SECRET=$secret",
    "OIS_SCOPES=$($e.oisScopes)",
    'OIS_TOKEN_URL=',
    "BACKEND_URL=$($e.backendUrl)",
    'DASH_BASE_URL=',
    "SYNAPSE_DEV_APPLICATION=$($e.application)",
    'SYNAPSE_DEV_AGENT_DISCOVERY=false',  # pragma: allowlist secret
    '# Blank on purpose: ONESTREAM_CLOUD_SITE_ORIGIN breaks the local OAuth callback guard, SYNAPSE_REQUIRE_APPLICATION turns on multi-application mode, AZURE_STORAGE_* make Synapse read Blob Storage instead of the local mapping.',
    'ONESTREAM_CLOUD_SITE_ORIGIN=',
    'SYNAPSE_REQUIRE_APPLICATION=',
    'AZURE_STORAGE_CONNECTION_STRING=',
    'AZURE_STORAGE_ACCOUNT_NAME=',
    'AZURE_STORAGE_CONTAINER='
  )
  if ($style -eq 'path') { $lines += "SYNAPSE_LOCAL_MAPPING_PATH=$(Fwd $mappingPath)" }
  WriteUtf8 $envLocal (($lines -join "`n") + "`n")
  Private $envLocal
  Report OK 'OIS client secret' "from $source (value not shown)"
  Report OK 'mapping' "$(Fwd $mappingPath): $($e.application) -> $($e.backendUrl)$(if ($e.appUniqueId) { ', appUniqueId from the map' } else { ', no appUniqueId yet' })"
  Report OK '.env.local' "wrote $envLocal$(if ($state.hadEnvLocal) { '; the original is in .env.kyber-live/env.local.bak' })"
  if (-not $e.appUniqueId) { Report WARN 'appUniqueId' 'not in the map: after sign-in run discover, or chat calls fail' }
  if ($Port -ne 3000) { Report WARN 'port' "the OIS client may allow only https://localhost:3000/api/auth/callback/ois" }  # pragma: allowlist secret
  Report OK 'next' "start, then sign-in; restore when done"
}

function Invoke-Restore {
  $state = Read-State
  if (-not $state) {
    if (WrittenByUs) { Remove-Item -Force $envLocal; Report OK '.env.local' 'removed (written by live_env, no backup)' } else { Report OK 'restore' "nothing to restore under $Synapse" }
    return
  }
  $bak = Join-Path $stateDir 'env.local.bak'
  if ($state.hadEnvLocal -and (Test-Path $bak)) { Copy-Item $bak $envLocal -Force; Report OK '.env.local' 'original put back' }
  elseif (WrittenByUs) { Remove-Item -Force $envLocal; Report OK '.env.local' 'removed (there was none before setup)' }
  $fbak = Join-Path $stateDir 'mapping-fixture.bak'
  if ($state.style -eq 'fixture') {
    if (Test-Path $fbak) { Copy-Item $fbak $fixture -Force; Report OK 'mapping' 'dev-fixtures/application-backend-mapping.json put back' }
    elseif (-not $state.hadFixture -and (Test-Path $fixture)) { Remove-Item -Force $fixture; Report OK 'mapping' 'dev-fixtures/application-backend-mapping.json removed (there was none before setup)' }
  }
  Remove-Item -Recurse -Force $stateDir
  Report OK 'session' "deleted $stateDir (mapping, saved session and browser profile)"
}

function Invoke-Node([string]$ScriptName, [string[]]$Extra) {
  $state = Read-State
  if (-not $state) { Stop 'setup' "run setup first (no $statePath)" }
  & node (Join-Path $PSScriptRoot $ScriptName) --synapse $Synapse --state $statePath @Extra
  if ($LASTEXITCODE -ne 0) { exit 1 }
}

switch ($Action) {
  'check' { Invoke-Check; if ($script:failed) { exit 1 } }
  'setup' { Invoke-Setup }
  'restore' { Invoke-Restore }
  'discover' { Invoke-Node 'discover_app.mjs' @() }
  'sign-in' {
    $out = & (Join-Path $PSScriptRoot '../../kyber/scripts/ensure_playwright.ps1') -Dir $Synapse
    $out | Write-Output
    $pwDir = ($out | Where-Object { $_ -like 'PLAYWRIGHT_DIR=*' } | Select-Object -Last 1) -replace '^PLAYWRIGHT_DIR=', ''
    if (-not $pwDir) { Stop 'playwright' 'not ready (see above)' }
    Invoke-Node 'sign_in.mjs' @('--playwright-dir', $pwDir)
  }
  'start' {
    $state = Read-State
    if (-not $state -or -not (WrittenByUs)) { Stop 'setup' 'run setup first: .env.local was not written by live_env' }
    $node = Get-Node
    if (-not $node -or $node.Major -ne 24) { Stop 'node' "$(if ($node) { "$($node.Version) at $($node.Path)" } else { 'no node on PATH' }); Synapse needs Node 24: $nodeHint" }
    foreach ($line in Get-Content $envLocal) { if ($line -match '^([A-Z0-9_]+)=') { Remove-Item "Env:$($Matches[1])" -ErrorAction SilentlyContinue } }
    Remove-Item -Recurse -Force (Join-Path $Synapse '.next') -ErrorAction SilentlyContinue
    Report OK 'start' "https://localhost:$($state.port)/chat (accept the self-signed certificate); Ctrl+C stops it"
    Push-Location $Synapse
    try { & npx next dev --experimental-https -p $state.port } finally { Pop-Location }
  }
}
exit 0
