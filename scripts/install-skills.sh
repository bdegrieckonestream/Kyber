#!/usr/bin/env bash
# Install or update Kyber without Cursor's plugin system (macOS, Linux).
#
#   gh api repos/bdegrieckonestream/kyber/contents/scripts/install-skills.sh -H "Accept: application/vnd.github.raw" | bash
#   bash install-skills.sh [--no-pull] [--force] [--rule-repo DIR] [--check]
#
# For setups where a team admin blocks plugin imports. Cursor loads skills from
# ~/.cursor/skills with no plugin involved, so this keeps one full clone of
# Kyber (default ~/.kyber/kyber, or the clone this script sits in) and copies
# each skills/<name>/ folder into ~/.cursor/skills. Kyber's skills reach
# config/, PRINCIPLES.md, extensions/ and feedback/ through the plugin root, so
# the copies of `kyber` and `kyber-help` get a `.plugin-root` file holding the
# clone's path. Rerun the script, or /kyber setup update, to pull and re-sync.
#
# The `kyber` copy may also carry a `.config-repo` file naming your Kyber config
# repo, which Cloud Agents read (Settings > Skills > Sync copies it too). A rerun
# keeps it; KYBER_CONFIG_REPO=<owner/name|URL> sets it.
#
# Every copied folder carries a `.kyber-managed` file. A folder in
# ~/.cursor/skills without one is yours: it is skipped with a warning, never
# overwritten (--force replaces it). Managed folders Kyber no longer ships are
# removed.
#
# Cursor reads project rules only from <repo>/.cursor/rules, so the optional
# always-on rule (rules/kyber-start.mdc) is copied into one repo with --rule-repo.
# Without it, start a task with /kyber.
#
# Every run ends by checking the copies the way Cursor reads them (SKILL.md in its
# own folder, frontmatter with `name` matching the folder, a description of at
# most 1024 characters) and printing the folder Cursor must see. --check does only
# that, without pulling or copying.
#
# Options and environment: --no-pull (KYBER_NO_PULL=1) skips the pull;
# --force (KYBER_FORCE=1); --check (KYBER_CHECK=1); --rule-repo DIR (KYBER_RULE_REPO); KYBER_CLONE (clone
# folder); KYBER_SKILLS_DIR (default ~/.cursor/skills); KYBER_REPO (owner/name,
# default bdegrieckonestream/kyber); KYBER_REPO_URL (clone URL; wins);
# KYBER_HOME (default ~/.kyber).
set -euo pipefail

repo="${KYBER_REPO:-bdegrieckonestream/kyber}"
kyber_home="${KYBER_HOME:-$HOME/.kyber}"
skills_dir="${KYBER_SKILLS_DIR:-$HOME/.cursor/skills}"
no_pull="${KYBER_NO_PULL:-}"
force="${KYBER_FORCE:-}"
rule_repo="${KYBER_RULE_REPO:-}"
check="${KYBER_CHECK:-}"

while [ $# -gt 0 ]; do
  case "$1" in
    --no-pull) no_pull=1 ;;
    --force) force=1 ;;
    --check) check=1 ;;
    --rule-repo) shift; rule_repo="${1:-}" ;;
    *) printf 'error: unknown option %s\n' "$1" >&2; exit 1 ;;
  esac
  shift || true  # pragma: allowlist secret
done

say() { printf '%s\n' "$*"; }
warn() { printf 'warning: %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

version_of() {
  sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$1/.cursor-plugin/plugin.json" 2>/dev/null | head -n 1
}

command -v git >/dev/null 2>&1 || die "git is not installed"

# Reads each copy the way Cursor's docs say it does. Warnings only; Cursor still
# loads a skill that is over a limit.
check_installed() {
  local problems=0 checked=0 crlf=0 name f fm fmname desc
  for name in "$@"; do
    f="$skills_dir/$name/SKILL.md"
    if [ ! -f "$f" ]; then warn "$name: $f is missing"; problems=$((problems + 1)); continue; fi
    checked=$((checked + 1))
    if grep -q $'\r' "$f"; then crlf=$((crlf + 1)); fi
    if [ "$(head -c 3 "$f" | od -An -tx1 | tr -d ' \n')" = "efbbbf" ]; then warn "$name: SKILL.md starts with a byte order mark"; problems=$((problems + 1)); fi
    if [ "$(head -n 1 "$f" | tr -d '\r\357\273\277')" != "---" ]; then warn "$name: SKILL.md has no frontmatter between --- lines"; problems=$((problems + 1)); continue; fi
    fm="$(tr -d '\r' < "$f" | awk 'NR == 1 { next } /^---$/ { exit } { print }')"
    fmname="$(printf '%s\n' "$fm" | sed -n 's/^name:[[:space:]]*//p' | head -n 1 | sed "s/^[\"']//; s/[\"']\$//")"
    desc="$(printf '%s\n' "$fm" | sed -n 's/^description:[[:space:]]*//p' | head -n 1)"
    if [ "$fmname" != "$name" ]; then warn "$name: frontmatter name doesn't match the folder"; problems=$((problems + 1)); fi
    if [ -z "$desc" ]; then warn "$name: frontmatter has no description"; problems=$((problems + 1))
    elif [ "${#desc}" -gt 1026 ]; then warn "$name: description is over 1024 characters"; problems=$((problems + 1)); fi
  done
  say "Checked $checked skills in $skills_dir: $problems problems; $crlf use CRLF line endings"
  say "Cursor reads user skills from $skills_dir (one folder per skill, each with SKILL.md). Skills are listed when a chat starts: fully quit Cursor, reopen it, start a NEW chat, then type /kyber. Customize > Skills > User shows what Cursor found."
}

# The clone: the one this script sits in, else KYBER_CLONE, else ~/.kyber/kyber.
here=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  [ -f "$here/.cursor-plugin/plugin.json" ] || here=""
fi
if [ -n "${KYBER_CLONE:-}" ]; then
  clone="$KYBER_CLONE"
elif [ -n "$here" ]; then
  clone="$here"
else
  clone="$kyber_home/kyber"
fi

if [ -n "$check" ]; then
  [ -d "$clone/skills" ] || die "$clone is not a Kyber clone; nothing to check"
  names=()
  for src in "$clone"/skills/*/; do [ -f "$src/SKILL.md" ] && names+=("$(basename "$src")"); done
  check_installed "${names[@]}"
  if [ -f "$skills_dir/kyber/.plugin-root" ]; then say "kyber's .plugin-root names $(cat "$skills_dir/kyber/.plugin-root")"; else warn "$skills_dir/kyber/.plugin-root is missing; rerun the script without --check"; fi
  exit 0
fi

if [ -d "$clone/.git" ]; then
  if [ -n "$no_pull" ]; then
    say "Kyber $(version_of "$clone") at $clone (not pulling)"
  else
    old="$(version_of "$clone")"
    say "Updating $clone"
    git -C "$clone" pull --ff-only || die "git pull failed in $clone; fix it there and rerun"
    new="$(version_of "$clone")"
    if [ "$old" = "$new" ]; then
      say "Kyber is at ${new:-an unknown version} (no version change)"
    else
      say "Kyber updated: ${old:-unknown} -> ${new:-unknown}"
    fi
  fi
elif [ -e "$clone" ] && [ -n "$(ls -A "$clone" 2>/dev/null)" ]; then
  die "$clone exists but is not a git clone; move it aside and rerun"
else
  mkdir -p "$(dirname "$clone")"
  say "Cloning $repo into $clone"
  if [ -n "${KYBER_REPO_URL:-}" ]; then
    git clone "$KYBER_REPO_URL" "$clone"
  elif command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    gh repo clone "$repo" "$clone"
  else
    git clone "https://github.com/$repo.git" "$clone"
  fi
  say "Kyber installed: $(version_of "$clone")"
fi

[ -d "$clone/skills" ] || die "$clone has no skills folder; is it a Kyber clone?"
clone="$(cd "$clone" && pwd)"
version="$(version_of "$clone")"
commit="$(git -C "$clone" rev-parse --short HEAD 2>/dev/null || echo unknown)"

mkdir -p "$skills_dir"
installed=0
skipped=0
removed=0
shipped=" "

for src in "$clone"/skills/*/; do
  [ -f "$src/SKILL.md" ] || continue
  name="$(basename "$src")"
  shipped="$shipped$name "
  dest="$skills_dir/$name"
  if [ -e "$dest" ] && [ ! -f "$dest/.kyber-managed" ] && [ -z "$force" ]; then
    warn "skipped $name: $dest exists and Kyber didn't put it there (KYBER_FORCE=1 or --force replaces it)"
    skipped=$((skipped + 1))
    continue
  fi
  config_repo=""
  [ -f "$dest/.config-repo" ] && config_repo="$(cat "$dest/.config-repo")"
  rm -rf "$dest"
  cp -R "${src%/}" "$dest"
  find "$dest" -name __pycache__ -type d -prune -exec rm -rf {} +
  printf 'kyber %s %s\n' "$version" "$commit" > "$dest/.kyber-managed"
  case "$name" in
    kyber|kyber-help) printf '%s\n' "$clone" > "$dest/.plugin-root" ;;
  esac
  if [ "$name" = kyber ]; then
    [ -n "${KYBER_CONFIG_REPO:-}" ] && [ "$KYBER_CONFIG_REPO" != none ] && config_repo="$KYBER_CONFIG_REPO"
    [ -n "$config_repo" ] && printf '%s\n' "$config_repo" > "$dest/.config-repo"
  fi
  installed=$((installed + 1))
done

for dest in "$skills_dir"/*/; do
  [ -f "$dest/.kyber-managed" ] || continue
  name="$(basename "$dest")"
  case "$shipped" in
    *" $name "*) ;;
    *) rm -rf "${dest%/}"; removed=$((removed + 1)) ;;
  esac
done

say "Copied $installed skills into $skills_dir (kyber $version, $commit); skipped $skipped, removed $removed no longer shipped"
names=()
for src in "$clone"/skills/*/; do [ -f "$src/SKILL.md" ] && names+=("$(basename "$src")"); done
check_installed "${names[@]}"
if [ "$skipped" -gt 0 ] && [ ! -f "$skills_dir/kyber/.kyber-managed" ]; then
  die "the kyber skill itself was skipped, so /kyber would not use this clone; move $skills_dir/kyber aside or rerun with --force"
fi

if [ -n "$rule_repo" ]; then
  [ -d "$rule_repo" ] || die "--rule-repo $rule_repo is not a folder"
  mkdir -p "$rule_repo/.cursor/rules"
  cp "$clone/rules/kyber-start.mdc" "$rule_repo/.cursor/rules/kyber-start.mdc"
  say "Copied the start-with-/kyber rule into $rule_repo/.cursor/rules/"
fi

for stale in "$HOME/.cursor/plugins/local/kyber"; do
  if [ -f "$stale/.cursor-plugin/plugin.json" ] && [ "$(cd "$stale" && pwd)" != "$clone" ]; then
    warn "a Kyber plugin clone is at $stale. If your team ever allows local plugins, Cursor would load both copies; delete that folder."
  fi
done
cache="$HOME/.cursor/plugins"
if [ -d "$cache" ]; then
  pstack="$(find "$cache" -maxdepth 6 -path '*/.cursor-plugin/plugin.json' \
    -exec grep -lE '"name"[[:space:]]*:[[:space:]]*"pstack"' {} + 2>/dev/null || :)"
  if [ -n "$pstack" ]; then
    warn "a pstack plugin is in Cursor's plugin folder:"
    printf '%s\n' "$pstack" | sed 's/^/  /' >&2
    warn "uninstall pstack in Cursor (Customize > Plugins) if it's still installed. Cursor loads both copies of a same-named skill."
  fi
fi

if [ ! -f "$kyber_home/config.json" ]; then
  mkdir -p "$kyber_home"
  printf '{\n  "schemaVersion": 1\n}\n' > "$kyber_home/config.json"
  say "Created $kyber_home/config.json"
fi

say ""
say "Next: fully quit and reopen Cursor, start a new chat, and run /kyber setup."
say "Update later with /kyber setup update, or rerun this script."
