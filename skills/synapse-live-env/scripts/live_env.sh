#!/usr/bin/env bash
# Entry point for Linux (a Cursor cloud VM) and macOS: runs live_env.ps1 with the same arguments.
# usage: live_env.sh <check|setup|sign-in|discover|start|restore> -Synapse <dir> [-Environment <key>] [-Port 3000] [-Offline]
# Installs PowerShell first on Ubuntu or Debian when it is missing and sudo needs no password; otherwise says how.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if ! command -v pwsh >/dev/null 2>&1; then
  if [ -r /etc/os-release ] && . /etc/os-release && [ "${ID:-}" = ubuntu -o "${ID:-}" = debian ] && sudo -n true 2>/dev/null; then  # pragma: allowlist secret
    echo "OK    pwsh                 not found; installing PowerShell from packages.microsoft.com"
    tmp=$(mktemp)
    { curl -fsSL "https://packages.microsoft.com/config/$ID/$VERSION_ID/packages-microsoft-prod.deb" -o "$tmp" \
      && sudo dpkg -i "$tmp" && sudo apt-get update -q && sudo apt-get install -y powershell; } >/tmp/kyber-pwsh-install.log 2>&1
    rm -f "$tmp"
    command -v pwsh >/dev/null 2>&1 || { echo "FAIL  pwsh                 install failed; see /tmp/kyber-pwsh-install.log"; exit 1; }
  else
    echo "FAIL  pwsh                 not found; install PowerShell 7 (https://aka.ms/powershell) and run this again"
    exit 1
  fi
fi
exec pwsh -NoProfile -File "$here/live_env.ps1" "$@"
