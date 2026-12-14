"""Check that every v1 vendored item is still an untouched copy of its upstream.

Usage: python scripts/check_vendored.py [--root DIR] [--upstream REPO@COMMIT=DIR ...]

An item with origin other than personal and `kyber-version: "1"` must match
`upstream-path` in `upstream-repo` at `upstream-commit` (design section 8: an
untouched upstream copy is v1). The only differences allowed:

- the kyber keys under `metadata` (kyber-version, origin, upstream-*), plus the
  `metadata:` line itself when upstream had no metadata;
- when the upstream file has no frontmatter (pstack playbooks), a new
  frontmatter block holding only `name`, `description` and `metadata`,
  followed by one blank line;
- the playbook path move: a flat upstream `playbooks/<name>.md` lives at
  `playbooks/<name>/PLAYBOOK.md`;
- a router skill folder leaves out its `playbooks/` directory, which holds
  items of their own.

Every other file in a skill folder must be byte-identical with the same
executable bit. Upstream repos are fetched at the pinned commit unless
--upstream maps them to a local directory.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from kyber_items import PLAYBOOK, FrontmatterError, ItemRef, discover, is_router, parse_frontmatter

KYBER_KEY = re.compile(r"^  (kyber-version|origin|upstream-[a-z]+):")
ADDED_KEYS = re.compile(r"^(name|description):")


def split_frontmatter(text: str) -> tuple[list[str] | None, str]:
    """Frontmatter lines (without the --- fences) and the body after them."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---\n", 3)
    if end == -1:
        return None, text
    return text[4:end].split("\n"), text[end + 5:]


def strip_kyber_metadata(lines: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i] == "metadata:":
            j = i + 1
            kept = []
            while j < len(lines) and lines[j].startswith("  "):
                if not KYBER_KEY.match(lines[j]):
                    kept.append(lines[j])
                j += 1
            if kept:
                out += [lines[i], *kept]
            i = j
            continue
        out.append(lines[i])
        i += 1
    return out


def compare_entry(local: str, upstream: str, upstream_name: str | None = None) -> str | None:
    """Why local differs from upstream beyond kyber's allowed additions, or None."""
    local_fm, local_body = split_frontmatter(local)
    if local_fm is None:
        return "has no frontmatter"
    stripped = strip_kyber_metadata(local_fm)
    upstream_fm, upstream_body = split_frontmatter(upstream)
    if upstream_fm is None:
        extra = [line for line in stripped if not ADDED_KEYS.match(line)]
        if extra:
            return f"frontmatter adds more than name and description: {extra[0]!r}"
        if local_body != "\n" + upstream:
            return "body differs from upstream (expected one blank line after the frontmatter, then the upstream file)"
        return None
    if upstream_name:
        stripped = [f"name: {upstream_name}" if line.startswith("name: ") else line for line in stripped]
    if stripped != upstream_fm:
        diff = next(
            (f"{a!r} vs upstream {b!r}" for a, b in zip(stripped, upstream_fm) if a != b),
            f"{len(stripped)} lines vs upstream {len(upstream_fm)}",
        )
        return f"frontmatter differs beyond kyber metadata: {diff}"
    if local_body != upstream_body:
        return "body differs from upstream"
    return None


def files_under(folder: Path, skip_playbooks: bool) -> set[str]:
    files = set()
    for path in folder.rglob("*"):
        rel = path.relative_to(folder).as_posix()
        if path.is_file() and not (skip_playbooks and rel.split("/")[0] == "playbooks"):
            files.add(rel)
    return files


def executable(path: Path) -> bool:
    return bool(path.stat().st_mode & 0o111)


def check_item(root: Path, item: ItemRef, metadata: dict, upstream_root: Path) -> list[str]:
    upstream = upstream_root / metadata["upstream-path"]
    local_folder = root / item.folder
    entry_name = "PLAYBOOK.md" if item.kind == PLAYBOOK else "SKILL.md"
    upstream_name = metadata.get("upstream-name")

    if item.kind == PLAYBOOK and upstream.is_file():
        extra = sorted(files_under(local_folder, False) - {entry_name})
        if extra:
            return [f"v1 playbook folder holds files upstream does not have: {', '.join(extra)}"]
        why = compare_entry((local_folder / entry_name).read_text(encoding="utf-8"), upstream.read_text(encoding="utf-8"), upstream_name)
        return [why] if why else []

    if not upstream.is_dir():
        return [f"upstream path {metadata['upstream-path']} not found at {metadata['upstream-commit'][:12]}"]
    router = item.kind != PLAYBOOK and is_router(root, item.folder)
    local_files = files_under(local_folder, router)
    upstream_files = files_under(upstream, router)
    errors = []
    for rel in sorted(upstream_files - local_files):
        errors.append(f"missing upstream file {rel}")
    for rel in sorted(local_files - upstream_files):
        errors.append(f"file {rel} is not in upstream")
    for rel in sorted(local_files & upstream_files):
        mine, theirs = local_folder / rel, upstream / rel
        if rel == entry_name:
            why = compare_entry(mine.read_text(encoding="utf-8"), theirs.read_text(encoding="utf-8"), upstream_name)
            if why:
                errors.append(f"{rel}: {why}")
        elif mine.read_bytes() != theirs.read_bytes():
            errors.append(f"{rel} differs from upstream")
        elif executable(mine) != executable(theirs):
            errors.append(f"{rel} executable bit differs from upstream")
    return errors


def fetch(repo: str, commit: str, into: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=into, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    into.mkdir(parents=True)
    git("init", "-q")
    git("fetch", "-q", "--depth", "1", repo, commit)
    git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
    return into


def run(root: Path, overrides: dict[str, Path] | None = None) -> list[str]:
    overrides = overrides or {}
    problems: list[str] = []
    pending: list[tuple[ItemRef, dict]] = []
    for item in discover(root):
        try:
            metadata = parse_frontmatter((root / item.entry).read_text(encoding="utf-8")).get("metadata")
        except FrontmatterError:
            continue  # check_items reports it
        if not isinstance(metadata, dict) or metadata.get("kyber-version") != "1" or metadata.get("origin") in (None, "personal"):
            continue
        if not all(isinstance(metadata.get(k), str) for k in ("upstream-repo", "upstream-path", "upstream-commit")):
            continue  # check_items reports it
        pending.append((item, metadata))

    with tempfile.TemporaryDirectory(prefix="kyber-upstream-") as tmp:
        checkouts: dict[str, Path] = {}
        for item, metadata in pending:
            key = f"{metadata['upstream-repo']}@{metadata['upstream-commit']}"
            if key not in checkouts:
                if key in overrides:
                    checkouts[key] = overrides[key]
                else:
                    try:
                        checkouts[key] = fetch(metadata["upstream-repo"], metadata["upstream-commit"], Path(tmp) / str(len(checkouts)))
                    except subprocess.CalledProcessError as exc:
                        problems.append(f"cannot fetch {key}: {exc.stderr.decode(errors='replace').strip()}")
                        checkouts[key] = Path(os.devnull)
            if checkouts[key] == Path(os.devnull):
                continue
            for error in check_item(root, item, metadata, checkouts[key]):
                problems.append(f"{item.entry}: {error}")
    print(f"check_vendored: {len(pending)} v1 items compared with upstream")
    return problems


def parse_override(value: str) -> tuple[str, Path]:
    key, sep, path = value.rpartition("=")
    if not sep or "@" not in key:
        raise argparse.ArgumentTypeError(f"expected REPO@COMMIT=DIR, got {value!r}")
    return key, Path(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    parser.add_argument("--upstream", type=parse_override, action="append", default=[], metavar="REPO@COMMIT=DIR",
                        help="use a local checkout instead of fetching")
    args = parser.parse_args(argv)
    problems = run(args.root.resolve(), dict(args.upstream))
    for problem in problems:
        print(f"error: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
