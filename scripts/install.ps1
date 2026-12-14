# Install or update Kyber in Cursor's local plugin folder (Windows PowerShell 5.1 or PowerShell 7).
#
#   & ([scriptblock]::Create((gh api repos/bdegrieckonestream/kyber/contents/scripts/install.ps1 -H "Accept: application/vnd.github.raw" | Out-String)))
#
# Clones into $env:USERPROFILE\.cursor\plugins\local\kyber, or pulls if it's
# already there. Cursor skips symlinks in that folder, so this is a real clone.
# The repo is private: the clone uses `gh repo clone` when gh is signed in,
# else git over HTTPS with Git Credential Manager.
#
# Environment: KYBER_REPO (owner/name, default bdegrieckonestream/kyber),
# KYBER_REPO_URL (clone URL; wins over KYBER_REPO), KYBER_HOME (default ~\.kyber).
#
# Errors throw rather than exit, so the one-liner never closes your window.

function Install-Kyber {
    $repo = if ($env:KYBER_REPO) { $env:KYBER_REPO } else { 'bdegrieckonestream/kyber' }
    $userHome = if ($env:USERPROFILE) { $env:USERPROFILE } else { $HOME }
    $plugins = Join-Path $userHome '.cursor\plugins'
    $target = Join-Path $plugins 'local\kyber'
    $kyberHome = if ($env:KYBER_HOME) { $env:KYBER_HOME } else { Join-Path $userHome '.kyber' }

    function Get-KyberVersion([string]$folder) {
        try {
            (Get-Content -Raw (Join-Path $folder '.cursor-plugin\plugin.json') | ConvertFrom-Json).version
        } catch {
            $null
        }
    }

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw 'git is not installed'
    }

    if (Test-Path (Join-Path $target '.git')) {
        $old = Get-KyberVersion $target
        Write-Host "Updating $target"
        git -C $target pull --ff-only
        if ($LASTEXITCODE -ne 0) { throw "git pull failed in $target; fix it there and rerun" }
        $new = Get-KyberVersion $target
        if ($old -eq $new) {
            Write-Host "Kyber is at $new (no version change)"
        } else {
            Write-Host "Kyber updated: $old -> $new"
        }
    } elseif ((Test-Path $target) -and (Get-ChildItem -Force $target | Select-Object -First 1)) {
        throw "$target exists but is not a git clone; move it aside and rerun"
    } else {
        New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
        Write-Host "Cloning $repo into $target"
        $gh = Get-Command gh -ErrorAction SilentlyContinue
        $ghSignedIn = $null
        if ($gh -and -not $env:KYBER_REPO_URL) {
            $prior = $ErrorActionPreference
            $ErrorActionPreference = 'Continue'
            gh auth status *> $null
            $ghSignedIn = ($LASTEXITCODE -eq 0)
            $ErrorActionPreference = $prior
        }
        if ($env:KYBER_REPO_URL) {
            git clone $env:KYBER_REPO_URL $target
        } elseif ($ghSignedIn) {
            gh repo clone $repo $target
        } else {
            git clone "https://github.com/$repo.git" $target
        }
        if ($LASTEXITCODE -ne 0) { throw "cloning $repo failed" }
        Write-Host "Kyber installed: $(Get-KyberVersion $target)"
    }

    $cache = Join-Path $plugins 'cache'
    if (Test-Path $cache) {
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
    } else {
        Write-Warning "can't tell whether pstack is installed: $cache doesn't exist. If it is, uninstall it in Cursor (Customize > Plugins)."
    }

    $config = Join-Path $kyberHome 'config.json'
    if (-not (Test-Path $config)) {
        New-Item -ItemType Directory -Force $kyberHome | Out-Null
        # WriteAllText writes UTF-8 without a BOM; Set-Content -Encoding UTF8 in PowerShell 5.1 adds one, which Python's json rejects.
        [System.IO.File]::WriteAllText($config, "{`n  `"schemaVersion`": 1`n}`n")
        Write-Host "Created $config"
    }

    Write-Host ''
    Write-Host 'Next: restart Cursor (or run Developer: Reload Window), then run /kyber setup.'
    Write-Host 'If kyber is not listed under Customize, your team may block local plugins: see "If kyber doesn''t show up" in the README.'
}

Install-Kyber
