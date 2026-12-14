# Install or update Kyber without Cursor's plugin system (Windows PowerShell 5.1 or PowerShell 7).
#
#   & ([scriptblock]::Create((gh api repos/bdegrieckonestream/kyber/contents/scripts/install-skills.ps1 -H "Accept: application/vnd.github.raw" | Out-String)))
#   .\install-skills.ps1 [-NoPull] [-Force] [-RuleRepo DIR] [-Check]
#
# For setups where a team admin blocks plugin imports. Cursor loads skills from
# ~\.cursor\skills with no plugin involved, so this keeps one full clone of
# Kyber (default ~\.kyber\kyber, or the clone this script sits in) and copies
# each skills\<name>\ folder into ~\.cursor\skills. Kyber's skills reach
# config\, PRINCIPLES.md, extensions\ and feedback\ through the plugin root, so
# the copies of `kyber` and `kyber-help` get a `.plugin-root` file holding the
# clone's path. Rerun the script, or /kyber setup update, to pull and re-sync.
#
# The `kyber` copy may also carry a `.config-repo` file naming your Kyber config
# repo, which Cloud Agents read (Settings > Skills > Sync copies it too). A rerun
# keeps it; KYBER_CONFIG_REPO=<owner/name|URL> sets it.
#
# Every copied folder carries a `.kyber-managed` file. A folder in
# ~\.cursor\skills without one is yours: it is skipped with a warning, never
# overwritten (-Force replaces it). Managed folders Kyber no longer ships are
# removed.
#
# Cursor reads project rules only from <repo>\.cursor\rules, so the optional
# always-on rule (rules\kyber-start.mdc) is copied into one repo with -RuleRepo.
# Without it, start a task with /kyber.
#
# Every run ends by checking the copies the way Cursor reads them (SKILL.md in its
# own folder, frontmatter with `name` matching the folder, a description of at
# most 1024 characters) and printing the folder Cursor must see. -Check does only
# that, without pulling or copying.
#
# The one-liner can't take parameters, so each has an environment variable:
# KYBER_NO_PULL=1, KYBER_FORCE=1, KYBER_RULE_REPO, KYBER_CHECK=1. Also KYBER_CLONE (clone
# folder), KYBER_SKILLS_DIR (default ~\.cursor\skills), KYBER_REPO (owner/name,
# default bdegrieckonestream/kyber), KYBER_REPO_URL (clone URL; wins) and
# KYBER_HOME (default ~\.kyber).
#
# Errors throw rather than exit, so the one-liner never closes your window.
param(
    [switch]$NoPull,
    [switch]$Force,
    [switch]$Check,
    [string]$RuleRepo
)

function Install-KyberSkills {
    param([bool]$NoPull, [bool]$Force, [bool]$Check, [string]$RuleRepo, [string]$ScriptRoot)

    $repo = if ($env:KYBER_REPO) { $env:KYBER_REPO } else { 'bdegrieckonestream/kyber' }
    $userHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $kyberHome = if ($env:KYBER_HOME) { $env:KYBER_HOME } else { Join-Path $userHome '.kyber' }
    $skillsDir = if ($env:KYBER_SKILLS_DIR) { $env:KYBER_SKILLS_DIR } else { Join-Path $userHome '.cursor\skills' }
    if ($env:KYBER_NO_PULL) { $NoPull = $true }  # pragma: allowlist secret
    if ($env:KYBER_FORCE) { $Force = $true }  # pragma: allowlist secret
    if ($env:KYBER_CHECK) { $Check = $true }  # pragma: allowlist secret
    if (-not $RuleRepo -and $env:KYBER_RULE_REPO) { $RuleRepo = $env:KYBER_RULE_REPO }

    function Get-KyberVersion([string]$folder) {
        try {
            (Get-Content -Raw (Join-Path $folder '.cursor-plugin\plugin.json') | ConvertFrom-Json).version
        } catch {
            $null
        }
    }

    # UTF-8 without a BOM: Set-Content -Encoding UTF8 in PowerShell 5.1 adds one.
    function Write-Plain([string]$path, [string]$text) {
        [System.IO.File]::WriteAllText($path, $text)
    }

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw 'git is not installed'
    }

    # Reads each copy the way Cursor's docs say it does: SKILL.md inside its own folder,
    # frontmatter with `name` equal to the folder and a description of 1024 characters
    # at most. Warnings only; Cursor still loads a skill that is over a limit.
    function Test-KyberSkills([string]$dir, [string[]]$names) {
        $problems = 0
        $crlf = 0
        $checked = 0
        foreach ($name in $names) {
            $file = Join-Path $dir "$name\SKILL.md"
            if (-not (Test-Path $file)) { Write-Warning "${name}: $file is missing"; $problems++; continue }
            $checked++
            $text = [System.IO.File]::ReadAllText($file)
            if ($text.Contains("`r`n")) { $crlf++ }
            if ($text.Length -gt 0 -and [int][char]$text[0] -eq 0xFEFF) { Write-Warning "${name}: SKILL.md starts with a byte order mark"; $problems++ }
            $front = [regex]::Match($text.TrimStart([char]0xFEFF), '^---\r?\n(.*?)\r?\n---', 'Singleline')
            if (-not $front.Success) { Write-Warning "${name}: SKILL.md has no frontmatter between --- lines"; $problems++; continue }
            $fm = $front.Groups[1].Value
            $nameLine = [regex]::Match($fm, '(?m)^name:\s*(.+?)\s*$')
            $descLine = [regex]::Match($fm, '(?m)^description:\s*(.+?)\s*$')
            if (-not $nameLine.Success -or $nameLine.Groups[1].Value.Trim([char[]]@('"', "'")) -ne $name) { Write-Warning "${name}: frontmatter name doesn't match the folder"; $problems++ }
            if (-not $descLine.Success) { Write-Warning "${name}: frontmatter has no description"; $problems++ }
            elseif ($descLine.Groups[1].Value.Length -gt 1026) { Write-Warning "${name}: description is over 1024 characters"; $problems++ }
        }
        Write-Host "Checked $checked skills in ${dir}: $problems problems; $crlf use CRLF line endings"
        Write-Host "Cursor reads user skills from $dir (one folder per skill, each with SKILL.md). Skills are listed when a chat starts: fully quit Cursor (File > Exit), reopen it, start a NEW chat, then type /kyber. Customize > Skills > User shows what Cursor found."
    }

    # The clone: KYBER_CLONE, else the one this script sits in, else ~\.kyber\kyber.
    $here = $null
    if ($ScriptRoot) {
        $candidate = Split-Path -Parent $ScriptRoot
        if (Test-Path (Join-Path $candidate '.cursor-plugin\plugin.json')) { $here = $candidate }
    }
    $clone = if ($env:KYBER_CLONE) { $env:KYBER_CLONE } elseif ($here) { $here } else { Join-Path $kyberHome 'kyber' }

    if ($Check) {
        if (-not (Test-Path (Join-Path $clone 'skills'))) { throw "$clone is not a Kyber clone; nothing to check" }
        $names = @(Get-ChildItem -Directory (Join-Path $clone 'skills') | Where-Object { Test-Path (Join-Path $_.FullName 'SKILL.md') } | ForEach-Object { $_.Name })
        Test-KyberSkills $skillsDir $names
        $pointer = Join-Path $skillsDir 'kyber\.plugin-root'
        if (Test-Path $pointer) { Write-Host "kyber's .plugin-root names $((Get-Content -Raw $pointer).Trim())" } else { Write-Warning "$pointer is missing; rerun the script without -Check" }
        return
    }

    if (Test-Path (Join-Path $clone '.git')) {
        if ($NoPull) {
            Write-Host "Kyber $(Get-KyberVersion $clone) at $clone (not pulling)"
        } else {
            $old = Get-KyberVersion $clone
            Write-Host "Updating $clone"
            git -C $clone pull --ff-only
            if ($LASTEXITCODE -ne 0) { throw "git pull failed in $clone; fix it there and rerun" }
            $new = Get-KyberVersion $clone
            if ($old -eq $new) {
                Write-Host "Kyber is at $new (no version change)"
            } else {
                Write-Host "Kyber updated: $old -> $new"
            }
        }
    } elseif ((Test-Path $clone) -and (Get-ChildItem -Force $clone | Select-Object -First 1)) {
        throw "$clone exists but is not a git clone; move it aside and rerun"
    } else {
        New-Item -ItemType Directory -Force (Split-Path $clone) | Out-Null
        Write-Host "Cloning $repo into $clone"
        $gh = Get-Command gh -ErrorAction SilentlyContinue
        $ghSignedIn = $false  # pragma: allowlist secret
        if ($gh -and -not $env:KYBER_REPO_URL) {
            $prior = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            gh auth status *> $null
            $ghSignedIn = ($LASTEXITCODE -eq 0)
            $ErrorActionPreference = $prior
        }
        if ($env:KYBER_REPO_URL) {
            git clone $env:KYBER_REPO_URL $clone
        } elseif ($ghSignedIn) {
            gh repo clone $repo $clone
        } else {
            git clone "https://github.com/$repo.git" $clone
        }
        if ($LASTEXITCODE -ne 0) { throw "cloning $repo failed" }
        Write-Host "Kyber installed: $(Get-KyberVersion $clone)"
    }

    if (-not (Test-Path (Join-Path $clone 'skills'))) { throw "$clone has no skills folder; is it a Kyber clone?" }
    $clone = (Resolve-Path $clone).Path
    $version = Get-KyberVersion $clone
    $commit = (git -C $clone rev-parse --short HEAD 2>$null)
    if (-not $commit) { $commit = 'unknown' }

    New-Item -ItemType Directory -Force $skillsDir | Out-Null
    $installed = 0
    $skipped = 0
    $removed = 0
    $shipped = @{}

    foreach ($src in Get-ChildItem -Directory (Join-Path $clone 'skills')) {
        if (-not (Test-Path (Join-Path $src.FullName 'SKILL.md'))) { continue }
        $name = $src.Name
        $shipped[$name] = $true  # pragma: allowlist secret
        $dest = Join-Path $skillsDir $name
        if ((Test-Path $dest) -and -not (Test-Path (Join-Path $dest '.kyber-managed')) -and -not $Force) {
            Write-Warning "skipped ${name}: $dest exists and Kyber didn't put it there (KYBER_FORCE=1 or -Force replaces it)"
            $skipped++
            continue
        }
        $configRepo = ''
        $kept = Join-Path $dest '.config-repo'
        if (Test-Path $kept) { $configRepo = (Get-Content -Raw $kept).Trim() }
        if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
        Copy-Item -Recurse -Force $src.FullName $dest
        Get-ChildItem -Recurse -Force -Directory -Filter '__pycache__' $dest | Remove-Item -Recurse -Force
        Write-Plain (Join-Path $dest '.kyber-managed') "kyber $version $commit`n"
        if ($name -eq 'kyber' -or $name -eq 'kyber-help') {
            Write-Plain (Join-Path $dest '.plugin-root') "$clone`n"
        }
        if ($name -eq 'kyber') {
            if ($env:KYBER_CONFIG_REPO -and $env:KYBER_CONFIG_REPO -ne 'none') { $configRepo = $env:KYBER_CONFIG_REPO }
            if ($configRepo) { Write-Plain (Join-Path $dest '.config-repo') "$configRepo`n" }
        }
        $installed++
    }

    foreach ($dest in Get-ChildItem -Directory $skillsDir) {
        if ((Test-Path (Join-Path $dest.FullName '.kyber-managed')) -and -not $shipped.ContainsKey($dest.Name)) {
            Remove-Item -Recurse -Force $dest.FullName
            $removed++
        }
    }

    Write-Host "Copied $installed skills into $skillsDir (kyber $version, $commit); skipped $skipped, removed $removed no longer shipped"
    Test-KyberSkills $skillsDir @($shipped.Keys | Sort-Object)
    if ($skipped -gt 0 -and -not (Test-Path (Join-Path $skillsDir 'kyber\.kyber-managed'))) {
        throw "the kyber skill itself was skipped, so /kyber would not use this clone; move $(Join-Path $skillsDir 'kyber') aside or rerun with -Force"
    }

    if ($RuleRepo) {
        if (-not (Test-Path $RuleRepo -PathType Container)) { throw "-RuleRepo $RuleRepo is not a folder" }
        $rules = Join-Path $RuleRepo '.cursor\rules'
        New-Item -ItemType Directory -Force $rules | Out-Null
        Copy-Item -Force (Join-Path $clone 'rules\kyber-start.mdc') (Join-Path $rules 'kyber-start.mdc')
        Write-Host "Copied the start-with-/kyber rule into $rules"
    }

    $plugins = Join-Path $userHome '.cursor\plugins'
    $stale = Join-Path $plugins 'local\kyber'
    if ((Test-Path (Join-Path $stale '.cursor-plugin\plugin.json')) -and ((Resolve-Path $stale).Path -ne $clone)) {
        Write-Warning "a Kyber plugin clone is at $stale. If your team ever allows local plugins, Cursor would load both copies; delete that folder."
    }
    if (Test-Path $plugins) {
        $pstack = @(
            Get-ChildItem -Path $plugins -Recurse -Depth 5 -Force -Filter plugin.json -ErrorAction SilentlyContinue |
                Where-Object { $_.Directory.Name -eq '.cursor-plugin' } |
                Where-Object {
                    try { (Get-Content -Raw $_.FullName | ConvertFrom-Json).name -eq 'pstack' } catch { }
                } |
                ForEach-Object { $_.FullName }
        )
        if ($pstack.Count -gt 0) {
            Write-Warning "a pstack plugin is in Cursor's plugin folder:"
            $pstack | ForEach-Object { Write-Warning "  $_" }
            Write-Warning "uninstall pstack in Cursor (Customize > Plugins) if it's still installed. Cursor loads both copies of a same-named skill."
        }
    }

    $config = Join-Path $kyberHome 'config.json'
    if (-not (Test-Path $config)) {
        New-Item -ItemType Directory -Force $kyberHome | Out-Null
        Write-Plain $config "{`n  `"schemaVersion`": 1`n}`n"
        Write-Host "Created $config"
    }

    Write-Host ''
    Write-Host 'Next: fully quit and reopen Cursor, start a new chat, and run /kyber setup.'
    Write-Host 'Update later with /kyber setup update, or rerun this script.'
}

Install-KyberSkills -NoPull ([bool]$NoPull) -Force ([bool]$Force) -Check ([bool]$Check) -RuleRepo $RuleRepo -ScriptRoot $PSScriptRoot
