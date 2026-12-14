"""Check feedback entries and usage files against Kyber's record formats.

Usage: python scripts/check_records.py [--root DIR] [--base REF]

- feedback/*.md (except README.md): the file name, frontmatter and sections of
  a feedback entry (see feedback/README.md), and that a cited `principle` is in
  PRINCIPLES.md.
- usage/*.md (except README.md): the title, table header and every row of a
  monthly usage file (see usage/README.md).
- With --base, usage files are append-only: each one must start with its text
  at the merge base.

The rules live in skills/kyber/scripts/kyber_records.py, which the run writer
uses too.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from kyber_items import FrontmatterError, body, parse_frontmatter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "kyber" / "scripts"))

import kyber_records as kr  # noqa: E402

README = "README.md"


def record_files(root: Path, folder: str) -> list[Path]:
    path = root / folder
    if not path.is_dir():
        return []
    return sorted(p for p in path.iterdir() if p.is_file() and p.name != README)


def check_feedback(root: Path) -> list[str]:
    errors: list[str] = []
    files = record_files(root, "feedback")
    siblings = {p.name for p in files}
    principles = kr.load_principles(root)
    for path in files:
        where = f"feedback/{path.name}"
        if path.suffix != ".md":
            errors.append(f"{where}: only Markdown entries and README.md belong in feedback/")
            continue
        text = path.read_text(encoding="utf-8")
        try:
            fm = parse_frontmatter(text)
        except FrontmatterError as exc:
            errors.append(f"{where}: {exc}")
            continue
        errors += [f"{where}: {e}" for e in kr.validate_feedback(path.name, fm, body(text), siblings, principles)]
    return errors


def check_usage(root: Path) -> list[str]:
    errors: list[str] = []
    for path in record_files(root, "usage"):
        errors += [f"usage/{path.name}: {e}" for e in kr.validate_usage(path.name, path.read_text(encoding="utf-8"))]
    return errors


def check_append_only(root: Path, base_ref: str) -> list[str]:
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")

    merge_base = git("merge-base", base_ref, "HEAD")
    if merge_base.returncode != 0:
        return [f"git merge-base {base_ref} HEAD failed: {merge_base.stderr.strip()}"]
    base = merge_base.stdout.strip()
    listed = git("ls-tree", "-r", "--name-only", base, "--", "usage/")
    errors: list[str] = []
    for rel in listed.stdout.splitlines():
        if Path(rel).name == README:
            continue
        old = git("show", f"{base}:{rel}").stdout
        path = root / rel
        if not path.is_file():
            errors.append(f"{rel}: usage files are append-only, but this one was deleted")
        elif not path.read_text(encoding="utf-8").startswith(old):
            errors.append(f"{rel}: usage files are append-only; lines at {base_ref} were changed or removed")
    return errors


def run(root: Path, base_ref: str | None = None) -> list[str]:
    errors = check_feedback(root) + check_usage(root)
    if base_ref:
        errors += check_append_only(root, base_ref)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    parser.add_argument("--base", help="base ref for the append-only check on usage files")
    args = parser.parse_args(argv)
    errors = run(args.root.resolve(), args.base)
    for error in errors:
        print(f"error: {error}")
    feedback, usage = record_files(args.root, "feedback"), record_files(args.root, "usage")
    print(f"check_records: {len(feedback)} feedback entr{'y' if len(feedback) == 1 else 'ies'}, {len(usage)} usage file(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
