#!/usr/bin/env bash
# Make sure Playwright and a headless Chromium are ready before a UI proof captures anything.
#
# Usage: ensure_playwright.sh [--dir DIR] [--version SPEC] [--install-here] [--check]
#
#   --dir DIR        the repo (or harness) whose Playwright to prefer; default: the current folder
#   --version SPEC   the @playwright/test version to use; default: DIR's installed copy, else the
#                    version DIR's package-lock.json or package.json pins, else latest
#   --install-here   install a missing package into DIR itself (only for a folder Kyber owns, such as
#                    the os-test-ui harness). Without it a missing package goes to a cache outside the
#                    repo, so a product repo never gains a file or a dependency
#   --check          detect only; install nothing
#
# Prints one OK, WARN or FAIL line per item and, when ready, PLAYWRIGHT_DIR= (the folder whose
# node_modules holds the package) and PLAYWRIGHT_VERSION=. Exits 0 when ready, 1 when not.
set -uo pipefail

dir=$PWD version="" install_here=0 check=0
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) dir=$2; shift 2 ;;
    --version) version=$2; shift 2 ;;
    --install-here) install_here=1; shift ;;
    --check) check=1; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
dir=$(cd "$dir" 2>/dev/null && pwd) || { echo "FAIL  playwright            no folder $dir"; exit 1; }
log=$(mktemp)
trap 'rm -f "$log"' EXIT

report() { printf '%-4s  %-20s %s\n' "$1" "$2" "$3"; }

not_ready() {
  report FAIL "$1" "$2"
  if [ -s "$log" ]; then tail -n 8 "$log" | sed 's/^/      | /'; fi
  echo
  echo "Not ready: UI proof cannot run on this machine until this is fixed. Tell the user; do not skip the proof."
  exit 1
}

why() {
  if grep -qiE 'ENOTFOUND|EAI_AGAIN|ETIMEDOUT|ECONNREFUSED|ECONNRESET|getaddrinfo|socket hang up|network|proxy|certificate|E403|403 Forbidden' "$log"; then
    echo "no network, or the registry or download host is blocked"
  elif grep -qiE 'sudo|password is required|EACCES|EPERM|permission denied|not permitted' "$log"; then
    echo "no permission (needs sudo or a writable folder)"
  elif grep -qiE 'ENOSPC|no space left' "$log"; then
    echo "disk full"
  else
    echo "install failed"
  fi
}

run() { "$@" >"$log" 2>&1; }

command -v node >/dev/null 2>&1 || not_ready node "not on PATH; install Node.js 18 or later first"
command -v npm >/dev/null 2>&1 || not_ready npm "not on PATH; install Node.js 18 or later first"

pkg_in() { # prints the Playwright package installed under $1, if any
  for p in @playwright/test playwright; do
    if [ -f "$1/node_modules/$p/package.json" ]; then echo "$p"; return; fi
  done
}

pinned() { # prints "<package> <spec>" from DIR's package-lock.json, else its package.json
  [ -f "$dir/package.json" ] || return 0
  node -e '
    const fs = require("fs"), path = require("path");
    const p = JSON.parse(fs.readFileSync(path.join(process.argv[1], "package.json"), "utf8"));
    let lock = {};
    try { lock = JSON.parse(fs.readFileSync(path.join(process.argv[1], "package-lock.json"), "utf8")).packages || {}; } catch {}
    const d = Object.assign({}, p.optionalDependencies, p.dependencies, p.devDependencies);
    for (const n of ["@playwright/test", "playwright"]) if (d[n]) {
      console.log(n + " " + ((lock["node_modules/" + n] || {}).version || d[n]));
      break;
    }
  ' "$dir" 2>/dev/null
}

installed_version() { node -p "require(process.argv[1]).version" "$1/node_modules/$2/package.json"; }

pkg=$(pkg_in "$dir") pkg_dir=""
read -r pin_pkg pin_spec <<<"$(pinned)"
if [ -n "$pkg" ] && { [ -z "$version" ] || [ "$version" = "$(installed_version "$dir" "$pkg")" ]; }; then
  pkg_dir=$dir
  report OK package "$pkg $(installed_version "$dir" "$pkg") in $dir"
else
  pkg=${pin_pkg:-@playwright/test}
  spec=${version:-${pin_spec:-latest}}
  if [ "$install_here" = 1 ]; then
    target=$dir
  else
    target=${KYBER_PLAYWRIGHT_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/kyber-playwright}/$(printf '%s' "$spec" | tr -c 'A-Za-z0-9._-' '_')
  fi
  if [ -n "$(pkg_in "$target")" ]; then
    pkg=$(pkg_in "$target") pkg_dir=$target
    report OK package "$pkg $(installed_version "$target" "$pkg") in $target"
  elif [ "$check" = 1 ]; then
    not_ready package "$pkg $spec is not installed (run without --check to install it)"
  else
    source="the repo's pin"; [ -n "$version" ] && source="--version"; [ -z "$version$pin_spec" ] && source="no pin found"
    report ... package "installing $pkg@$spec ($source) into $target"
    mkdir -p "$target" 2>"$log" || not_ready package "cannot create $target: $(why)"
    if [ "$install_here" = 1 ] && [ -n "$pin_spec" ] && [ -z "$version" ]; then
      run npm install --prefix "$target" --no-audit --no-fund
    else
      run npm install --prefix "$target" --no-save --no-audit --no-fund "$pkg@$spec"
    fi || not_ready package "npm could not install $pkg@$spec: $(why)"
    [ -n "$(pkg_in "$target")" ] || not_ready package "npm finished but $pkg is not under $target"
    pkg=$(pkg_in "$target") pkg_dir=$target
    report OK package "$pkg $(installed_version "$pkg_dir" "$pkg") installed in $pkg_dir"
  fi
fi

cli="$pkg_dir/node_modules/$pkg/cli.js"
chromium_path() {
  node -e 'process.stdout.write(require(require.resolve(process.argv[2], { paths: [process.argv[1]] })).chromium.executablePath())' "$pkg_dir" "$pkg" 2>/dev/null
}
launch() {
  node -e '
    const { chromium } = require(require.resolve(process.argv[2], { paths: [process.argv[1]] }));
    chromium.launch({ headless: true }).then(b => b.close()).catch(e => { console.error(e.message); process.exit(1); }); // pragma: allowlist secret
  ' "$pkg_dir" "$pkg" >"$log" 2>&1
}

browser=$(chromium_path)
if [ -n "$browser" ] && [ -e "$browser" ]; then
  report OK chromium "$browser"
elif [ "$check" = 1 ]; then
  not_ready chromium "not downloaded for this Playwright version (run without --check to install it)"
else
  deps=""
  if [ "$(uname -s)" = Linux ]; then
    if [ "$(id -u)" = 0 ] || sudo -n true 2>/dev/null; then deps=--with-deps # pragma: allowlist secret
    else report WARN chromium "no passwordless sudo, so system libraries are not installed; the launch check below shows if any are missing"
    fi
  fi
  report ... chromium "installing: playwright install ${deps:+$deps }chromium"
  run node "$cli" install $deps chromium || not_ready chromium "playwright install ${deps:+$deps }chromium failed: $(why)"
  browser=$(chromium_path)
  [ -n "$browser" ] && [ -e "$browser" ] || not_ready chromium "install finished but no browser at ${browser:-an unknown path}"
  report OK chromium "$browser"
fi

if launch; then
  report OK launch "headless Chromium starts"
elif grep -qiE 'missing dependencies|shared libraries|install-deps' "$log"; then
  not_ready launch "Chromium needs system libraries; run: sudo node $cli install-deps chromium"
else
  not_ready launch "headless Chromium does not start"
fi

echo "PLAYWRIGHT_DIR=$pkg_dir"
echo "PLAYWRIGHT_VERSION=$(installed_version "$pkg_dir" "$pkg")"
