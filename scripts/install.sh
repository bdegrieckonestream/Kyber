#!/usr/bin/env bash
# Install or update Kyber in Cursor's local plugin folder (macOS, Linux).
#
#   gh api repos/bdegrieckonestream/kyber/contents/scripts/install.sh -H "Accept: application/vnd.github.raw" | bash
#
# Clones into ~/.cursor/plugins/local/kyber, or pulls if it's already there.
# Cursor skips symlinks in that folder, so this is a real clone. The repo is
# private: the clone uses `gh repo clone` when gh is signed in, else git over
# HTTPS with your credential helper.
#
# Environment: KYBER_REPO (owner/name, default bdegrieckonestream/kyber),
# KYBER_REPO_URL (clone URL; wins over KYBER_REPO), KYBER_HOME (default ~/.kyber).
set -euo pipefail

repo="${KYBER_REPO:-bdegrieckonestream/kyber}"
plugins="$HOME/.cursor/plugins"
target="$plugins/local/kyber"
kyber_home="${KYBER_HOME:-$HOME/.kyber}"

say() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

version_of() {
  sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$1/.cursor-plugin/plugin.json" 2>/dev/null | head -n 1
}

command -v git >/dev/null 2>&1 || die "git is not installed"

if [ -d "$target/.git" ]; then
  old="$(version_of "$target")"
  say "Updating $target"
  git -C "$target" pull --ff-only || die "git pull failed in $target; fix it there and rerun"
  new="$(version_of "$target")"
  if [ "$old" = "$new" ]; then
    say "Kyber is at ${new:-an unknown version} (no version change)"
  else
    say "Kyber updated: ${old:-unknown} -> ${new:-unknown}"
  fi
elif [ -e "$target" ] && [ -n "$(ls -A "$target" 2>/dev/null)" ]; then
  die "$target exists but is not a git clone; move it aside and rerun"
else
  mkdir -p "$plugins/local"
  say "Cloning $repo into $target"
  if [ -n "${KYBER_REPO_URL:-}" ]; then
    git clone "$KYBER_REPO_URL" "$target"
  elif command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    gh repo clone "$repo" "$target"
  else
    git clone "https://github.com/$repo.git" "$target"
  fi
  say "Kyber installed: $(version_of "$target")"
fi

cache="$plugins/cache"
if [ -d "$cache" ]; then
  pstack="$(find "$plugins" -maxdepth 6 -path '*/.cursor-plugin/plugin.json' \
    -exec grep -lE '"name"[[:space:]]*:[[:space:]]*"pstack"' {} + 2>/dev/null || :)"
  if [ -n "$pstack" ]; then
    warn "a pstack plugin is in Cursor's plugin folder:"
    printf '%s\n' "$pstack" | sed 's/^/  /' >&2
    warn "uninstall pstack in Cursor (Customize > Plugins) if it's still installed. Cursor loads both copies of a same-named skill."
  fi
else
  warn "can't tell whether pstack is installed: $cache doesn't exist. If it is, uninstall it in Cursor (Customize > Plugins)."
fi

if [ ! -f "$kyber_home/config.json" ]; then
  mkdir -p "$kyber_home"
  printf '{\n  "schemaVersion": 1\n}\n' > "$kyber_home/config.json"
  say "Created $kyber_home/config.json"
fi

say ""
say "Next: restart Cursor (or run Developer: Reload Window), then run /kyber setup."
say "If kyber isn't listed under Customize, your team may block local plugins: see \"If kyber doesn't show up\" in the README."
