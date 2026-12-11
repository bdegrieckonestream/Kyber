"""Lint playbooks: no human branching, only known checkpoint tags.

Usage: python scripts/check_playbooks.py [--root DIR]

Scans every skills/*/playbooks/*/PLAYBOOK.md and its local-addendum.md.

- Playbooks are written for the agent. A step may carry an agent-decided
  condition ("if the diff touches Synapse UI, use os-test-ui") but never hands
  skill selection to a person ("ask the user which skill").
- Checkpoint tags read `[checkpoint: <phase>]` with a phase from the fixed set.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CHECKPOINT_PHASES = ("requirements", "design", "spec", "build", "verify", "pr")

_PERSON = r"(?:the\s+)?(?:user|human|person|operator|ben|benjamin)"
# What follows a choice verb when the choice is skill or path selection. Product
# calls ("let the user pick directions") stay allowed.
_SELECTION = r"(?:which|between|among|from|(?:the|a|an)\s+(?:skill|playbook|option|path|approach)s?\b|[.,;:)]|$)"
HUMAN_BRANCHING = [
    re.compile(rf"\bask\s+{_PERSON}\s+(?:which|what)\b", re.I),
    re.compile(rf"\bask\s+{_PERSON}\s+(?:whether|if)\s+(?:to\s+)?(?:use|run|invoke|call|apply)\b", re.I),
    re.compile(rf"\blet\s+{_PERSON}\s+(?:choose|pick|decide|select)\s*{_SELECTION}", re.I),
    re.compile(rf"\b{_PERSON}\s+(?:chooses|picks|decides|selects)\s*{_SELECTION}", re.I),
    re.compile(rf"\boffer\s+(?:{_PERSON}\s+)?(?:the\s+|a\s+)?(?:options|choices|choice|menu)\b", re.I),
    re.compile(rf"\bpresent\s+{_PERSON}\s+with\s+(?:the\s+|a\s+)?(?:options|choices|menu)\b", re.I),
    re.compile(r"\bwhich\s+skill\s+(?:do|would|should)\s+you\b", re.I),
]

CHECKPOINT = re.compile(r"\[\s*checkpoint\b([^\]]*)\]", re.I)
WELL_FORMED = re.compile(r"\[checkpoint: ([a-z]+)\]")


def playbook_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for folder in sorted((root / "skills").glob("*/playbooks/*/")):
        for name in ("PLAYBOOK.md", "local-addendum.md"):
            if (folder / name).is_file():
                files.append(folder / name)
    return files


def lint_text(text: str) -> list[tuple[int, str]]:
    problems: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for pattern in HUMAN_BRANCHING:
            match = pattern.search(line)
            if match:
                problems.append((
                    lineno,
                    f"human branching {match.group(0)!r}: the agent picks the skill; "
                    "write an agent-decided condition instead",
                ))
                break
        for match in CHECKPOINT.finditer(line):
            tag = match.group(0)
            well_formed = WELL_FORMED.fullmatch(tag)
            if not well_formed:
                problems.append((lineno, f"malformed checkpoint tag {tag!r}: write [checkpoint: <phase>]"))
            elif well_formed.group(1) not in CHECKPOINT_PHASES:
                problems.append((
                    lineno,
                    f"unknown checkpoint {well_formed.group(1)!r}: use one of {', '.join(CHECKPOINT_PHASES)}",
                ))
    return problems


def run(root: Path) -> list[str]:
    problems: list[str] = []
    files = playbook_files(root)
    for path in files:
        rel = path.relative_to(root).as_posix()
        for lineno, message in lint_text(path.read_text(encoding="utf-8")):
            problems.append(f"{rel}:{lineno}: {message}")
    print(f"check_playbooks: {len(files)} files checked")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    args = parser.parse_args(argv)
    problems = run(args.root.resolve())
    for problem in problems:
        print(f"error: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
