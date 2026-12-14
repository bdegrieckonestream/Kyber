#!/usr/bin/env python3
"""Update the Kyber plugin clone, and add a team layer, for /kyber setup.

Usage:
  kyber_install.py update
  kyber_install.py add-layer SOURCE [--dest DIR] [--link PATH]

`update` runs `git pull --ff-only` in the plugin folder (this script's plugin,
or --root) and prints the version and commit before and after. Cursor loads
the new files after a restart or Developer: Reload Window. When this script
runs from skills copied into ~/.cursor/skills by scripts/install-skills (a
`.plugin-root` file sits next to SKILL.md), `update` then runs that installer
with its pull step off, so the copies match the pulled clone.

`add-layer` takes an owner/name GitHub repo (for example
bdegrieckonestream/Kyber-OneStream), a clone URL, or a local folder. A repo is
cloned into ~/.kyber/layers/<name> (or --dest), or pulled when that clone
already exists; the clone uses `gh repo clone` when gh is signed in, else
`git clone https://github.com/<owner>/<name>.git`, so private repos work with
either gh or your git credential helper. A local folder is used as it is.
Then each scripts/link_*.py the layer ships runs from the layer folder, with
--link PATH as its argument when given (Kyber-OneStream's
link_onestream_developer.py points its onestream-developer link at your
checkout). Last, the layer is appended to `layers` in ~/.kyber/config.json
(left where it is when already listed) once it's checked to load.

Prints JSON. Exit 0 on success, 2 on an error (message on stderr; nothing is
written to config.json).

Standard library only. Set KYBER_HOME to use another folder than ~/.kyber.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kyber_config as kc  # noqa: E402

GITHUB_SLUG = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class InstallError(Exception):
    pass


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InstallError(f"can't run {cmd[0]}: {exc}") from exc


def git(*args: str, cwd: Path | None = None) -> str:
    proc = run(["git", *args], cwd=cwd)
    if proc.returncode:
        raise InstallError(f"git {' '.join(args)} failed: {(proc.stderr or proc.stdout).strip()}")
    return proc.stdout.strip()


def gh_signed_in() -> bool:
    return shutil.which("gh") is not None and run(["gh", "auth", "status"]).returncode == 0


def resync_command(root: Path, windows: bool | None = None) -> list[str]:
    if os.name == "nt" if windows is None else windows:
        shell = shutil.which("powershell") or shutil.which("pwsh") or "powershell"
        return [shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(root / "scripts" / "install-skills.ps1"), "-NoPull"]
    return ["bash", str(root / "scripts" / "install-skills.sh"), "--no-pull"]


def resync(root: Path) -> str:
    cmd = resync_command(root)
    env = {**os.environ, "KYBER_CLONE": str(root)}
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace", env=env)
    except OSError as exc:
        raise InstallError(f"pulled, but can't re-sync the copied skills ({cmd[0]}: {exc}); rerun scripts/install-skills from {root}") from exc
    if proc.returncode:
        raise InstallError(
            f"pulled, but re-syncing the copied skills failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()}\n"
            f"Rerun scripts/install-skills from {root}."
        )
    return (proc.stdout + proc.stderr).strip()


def copies_point_here(root: Path) -> bool:
    """Whether this skill folder is a copy whose `.plugin-root` names root (on a cloud VM it names the person's own machine, so there's nothing to re-sync)."""
    if not kc.POINTER.is_file():
        return False # pragma: allowlist secret
    try:
        return Path(kc.POINTER.read_text(encoding="utf-8-sig").strip()).expanduser().resolve() == root.resolve()
    except OSError:
        return False  # pragma: allowlist secret


def update(root: Path) -> dict:
    if not (root / ".git").exists():
        raise InstallError(
            f"{root} is not a git clone, so it can't update itself; reinstall with scripts/install.sh or scripts/install.ps1"
        )
    old, old_commit = kc.plugin_version(root), git("rev-parse", "HEAD", cwd=root)
    git("pull", "--ff-only", cwd=root)
    new, new_commit = kc.plugin_version(root), git("rev-parse", "HEAD", cwd=root)
    synced = copies_point_here(root)
    output = resync(root) if synced else None
    return {
        "folder": str(root),
        "old": old,
        "new": new,
        "oldCommit": old_commit,
        "newCommit": new_commit,
        "changed": old_commit != new_commit,
        "copiedSkills": synced,
        "cloud": kc.is_cloud(),
        "resync": output,
    }


def parse_source(source: str) -> tuple[str, str, str]:
    """(kind, value, name): a local folder, an owner/name GitHub repo, or a clone URL."""
    folder = Path(source).expanduser()
    if folder.is_dir():
        return "folder", str(folder.resolve()), folder.resolve().name
    if GITHUB_SLUG.match(source):
        return "github", source, source.split("/", 1)[1]
    if "://" in source or source.startswith("git@") or source.endswith(".git"):
        name = re.sub(r"\.git$", "", re.split(r"[/:]", source.rstrip("/"))[-1])
        return "url", source, name
    raise InstallError(f"{source!r} is not a folder, an owner/name GitHub repo, or a clone URL")


def fetch(kind: str, value: str, dest: Path) -> str:
    """Clone into dest, or pull when dest is already a clone. Returns what happened."""
    if (dest / ".git").exists():
        git("pull", "--ff-only", cwd=dest)
        return "pulled"
    if dest.exists() and any(dest.iterdir()):
        raise InstallError(f"{dest} exists but is not a git clone; move it aside or pass --dest")
    if kind == "github" and gh_signed_in():
        proc = run(["gh", "repo", "clone", value, str(dest)])
        if proc.returncode:
            raise InstallError(f"gh repo clone {value} failed: {(proc.stderr or proc.stdout).strip()}")
    else:
        git("clone", f"https://github.com/{value}.git" if kind == "github" else value, str(dest))
    return "cloned"


def run_links(layer: Path, link: str | None) -> list[dict]:
    results = []
    for script in sorted((layer / "scripts").glob("link_*.py")):
        proc = run([sys.executable, str(script), *([link] if link else [])], cwd=layer)
        output = (proc.stdout + proc.stderr).strip()
        if proc.returncode:
            raise InstallError(
                f"{script} failed (exit {proc.returncode}): {output}\n"
                "Rerun add-layer with --link <path to the checkout it needs>."
            )
        results.append({"script": str(script), "output": output})
    return results


def config_entry(folder: Path) -> str:
    """The layers entry for a folder: ~-relative when it's under your home folder, so the config moves between machines."""
    try:
        return "~/" + folder.relative_to(Path.home()).as_posix()
    except ValueError:
        return str(folder)


def setup_args(layers: list[str]) -> argparse.Namespace:
    return argparse.Namespace(
        checkins=None, budget=None, handle=None, records=None, role=None, layers=",".join(layers), dry_run=None
    )


def add_layer(root: Path, home: Path, source: str, dest: Path | None, link: str | None) -> dict:
    kind, value, name = parse_source(source)
    if kind == "folder":
        folder, action = Path(value), "used in place"
    else:
        folder = (dest or home / "layers" / name).expanduser().resolve()
        action = fetch(kind, value, folder)

    found = kc.layer_root(folder)
    if found is None:
        raise InstallError(f"{folder} has no {kc.LAYER_FILE} (or {kc.LAYER_DIR}/{kc.LAYER_FILE}), so it isn't a Kyber layer")
    links = run_links(found, link)

    user = kc.load_personal(home)
    layers = list(user.get("layers", []))
    listed = any(
        (kc.layer_root(kc.expand(entry, home)) or kc.expand(entry, home)).resolve() == found.resolve() for entry in layers
    )
    if not listed:
        layers.append(config_entry(folder))

    check = kc.resolve(root, home, None, user={**user, "layers": layers})
    loaded = [entry for entry in check["layers"] if Path(entry["path"]).resolve() == found.resolve()]
    if not loaded:
        problems = [w for w in check["warnings"] if str(found) in w or str(folder) in w] or check["warnings"]
        raise InstallError(f"the layer at {found} doesn't load: " + "; ".join(problems))
    written = kc.setup(root, home, setup_args(layers), None)
    return {
        "layer": loaded[0]["name"],
        "folder": str(found),
        "action": action,
        "links": links,
        "layers": layers,
        "written": written["written"],
        "warnings": [w for w in written["run"]["warnings"] if loaded[0]["name"] in w or str(found) in w],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=kc.PLUGIN_ROOT, help="plugin root (default: this script's plugin)")
    sub = parser.add_subparsers(dest="command", metavar="{update,add-layer}")
    sub.add_parser("update")
    p_layer = sub.add_parser("add-layer")
    p_layer.add_argument("source")
    p_layer.add_argument("--dest", type=Path)
    p_layer.add_argument("--link")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage(sys.stderr)
        return 2

    try:
        if args.command == "update":
            result = update(args.root)
        else:
            result = add_layer(args.root, kc.kyber_home(), args.source, args.dest, args.link)
    except (InstallError, kc.ConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
