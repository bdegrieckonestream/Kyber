#!/usr/bin/env bash
# bash port of write_npmrc.ps1 for a Linux VM without pwsh (an environment.json start command, for example).
# usage: write_npmrc.sh <path to .npmrc> [--force]
# Writes the @onestack Azure Artifacts feed credential from AZURE_DEV_OPS_PAT, else XPF_PACKAGE_PAT, and prints which
# one it used (never the value). Runs launched from the Cursor Teams integration get only team and environment
# secrets, so a personal AZURE_DEV_OPS_PAT is missing there while a team XPF_PACKAGE_PAT may be set.
# Leaves an existing file alone unless --force. Prints one OK or FAIL line; exits 1 when it writes nothing and no file is there.
set -euo pipefail
NPMRC=${1:?path to .npmrc}; FORCE=${2:-}
line() { printf '%-4s  %-22s %s\n' "$1" 'synapse .npmrc' "$2"; }
if [ -e "$NPMRC" ] && [ "$FORCE" != --force ]; then line OK "present at $NPMRC (not read)"; exit 0; fi
NAME=
for candidate in AZURE_DEV_OPS_PAT XPF_PACKAGE_PAT; do
  if [ -n "${!candidate:-}" ]; then NAME=$candidate; break; fi
done
if [ -z "$NAME" ]; then
  line FAIL 'neither AZURE_DEV_OPS_PAT nor XPF_PACKAGE_PAT is set, so npm cannot read @onestack/*. On a cloud agent add one as a team or environment secret (runs launched from Teams get no personal secrets); on a laptop, az login then npm run npmauth in the checkout.'
  exit 1
fi
FEED=//pkgs.dev.azure.com/AIOperationalAnalytics/_packaging/AIOperationalAnalytics/npm/registry/
B64=$(printf '%s' "${!NAME}" | base64 | tr -d '\n')
umask 077
printf '@onestack:registry=https:%s\n%s:username=ado\n%s:_password=%s\n%s:email=npm@example.com\n' "$FEED" "$FEED" "$FEED" "$B64" "$FEED" > "$NPMRC"
chmod 600 "$NPMRC"
line OK "written at $NPMRC from $NAME (gitignored; value not shown)"
