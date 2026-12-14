"""Shared helpers for the kyber CI checks: find items and read their frontmatter.

An item is a skill (skills/<name>/SKILL.md) or a playbook
(skills/<router>/playbooks/<name>/PLAYBOOK.md). A skill folder that holds a
playbooks/ directory is the router.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import NamedTuple

import yaml

SKILL = "skill"
PLAYBOOK = "playbook"


class FrontmatterError(ValueError):
    pass


class ItemRef(NamedTuple):
    kind: str
    name: str
    folder: str  # POSIX path relative to the repo root

    @property
    def entry(self) -> str:
        return f"{self.folder}/{'SKILL.md' if self.kind == SKILL else 'PLAYBOOK.md'}"

    def __str__(self) -> str:
        return f"{self.kind} `{self.name}`"


def item_for_path(path: str) -> ItemRef | None:
    """Map a repo-relative POSIX path to the item that owns it, or None."""
    parts = PurePosixPath(path).parts
    if len(parts) < 3 or parts[0] != "skills":
        return None
    skill = parts[1]
    if len(parts) >= 5 and parts[2] == "playbooks":
        return ItemRef(PLAYBOOK, parts[3], "/".join(parts[:4]))
    return ItemRef(SKILL, skill, "/".join(parts[:2]))


def discover(root: Path) -> list[ItemRef]:
    items: list[ItemRef] = []
    skills = root / "skills"
    if not skills.is_dir():
        return items
    for entry in sorted(skills.glob("*/SKILL.md")):
        items.append(ItemRef(SKILL, entry.parent.name, f"skills/{entry.parent.name}"))
    for entry in sorted(skills.glob("*/playbooks/*/PLAYBOOK.md")):
        folder = entry.parent.relative_to(root).as_posix()
        items.append(ItemRef(PLAYBOOK, entry.parent.name, folder))
    return items


def is_router(root: Path, skill_folder: str) -> bool:
    return (root / skill_folder / "playbooks").is_dir()


def parse_frontmatter(text: str) -> dict:
    """Return the YAML frontmatter of a Markdown file as a dict."""
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("no frontmatter: file must start with a '---' line")
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            block = "\n".join(lines[1:i])
            break
    else:
        raise FrontmatterError("frontmatter has no closing '---' line")
    try:
        data = yaml.safe_load(block)
    except yaml.YAMLError as exc:
        raise FrontmatterError(f"frontmatter is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise FrontmatterError("frontmatter must be a YAML mapping")
    return data


def body(text: str) -> str:
    """The Markdown after the frontmatter, or the whole text when there is none."""
    lines = text.lstrip("\ufeff").splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return "".join(lines)
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "".join(lines[i + 1 :])
    return ""


def kyber_version(frontmatter: dict) -> int | None:
    """The item's kyber-version as an int, or None when missing or malformed."""
    metadata = frontmatter.get("metadata")
    if not isinstance(metadata, dict):
        return None
    value = metadata.get("kyber-version")
    if isinstance(value, str) and value.isdigit() and int(value) >= 1:
        return int(value)
    return None
