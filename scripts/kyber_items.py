"""Shared helpers for the kyber CI checks: find items and read their frontmatter.

An item is a skill (skills/<name>/SKILL.md), a playbook
(skills/<router>/playbooks/<name>/PLAYBOOK.md) or an extension skill
(extensions/base/<base-skill>/SKILL.md; any other owner folder is reported by
check_items). The `kyber` skill and any skill
folder that holds a playbooks/ directory are routers.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import NamedTuple

import yaml

SKILL = "skill"
PLAYBOOK = "playbook"
EXTENSION = "extension"
ROUTER = "kyber"
BASE_OWNER = "base"


class FrontmatterError(ValueError):
    pass


class ItemRef(NamedTuple):
    kind: str
    name: str
    folder: str  # POSIX path relative to the repo root

    @property
    def entry(self) -> str:
        return f"{self.folder}/{'PLAYBOOK.md' if self.kind == PLAYBOOK else 'SKILL.md'}"

    @property
    def owner(self) -> str | None:
        """The extensions/<owner>/ folder an extension lives in, else None."""
        return self.folder.split("/")[1] if self.kind == EXTENSION else None

    @property
    def label(self) -> str:
        """How CHANGELOG lines and messages name the item: `<owner>/<base>` for extensions."""
        return f"{self.owner}/{self.name}" if self.kind == EXTENSION else self.name

    def __str__(self) -> str:
        return f"{self.kind} `{self.label}`"


def item_for_path(path: str) -> ItemRef | None:
    """Map a repo-relative POSIX path to the item that owns it, or None."""
    parts = PurePosixPath(path).parts
    if len(parts) >= 4 and parts[0] == "extensions":
        return ItemRef(EXTENSION, parts[2], "/".join(parts[:3]))
    if len(parts) < 3 or parts[0] != "skills":
        return None
    skill = parts[1]
    if len(parts) >= 5 and parts[2] == "playbooks":
        return ItemRef(PLAYBOOK, parts[3], "/".join(parts[:4]))
    return ItemRef(SKILL, skill, "/".join(parts[:2]))


def discover(root: Path) -> list[ItemRef]:
    items: list[ItemRef] = []
    skills = root / "skills"
    if skills.is_dir():
        for entry in sorted(skills.glob("*/SKILL.md")):
            items.append(ItemRef(SKILL, entry.parent.name, f"skills/{entry.parent.name}"))
        for entry in sorted(skills.glob("*/playbooks/*/PLAYBOOK.md")):
            folder = entry.parent.relative_to(root).as_posix()
            items.append(ItemRef(PLAYBOOK, entry.parent.name, folder))
    extensions = root / "extensions"
    if extensions.is_dir():
        for entry in sorted(extensions.glob("*/*/SKILL.md")):
            folder = entry.parent.relative_to(root).as_posix()
            items.append(ItemRef(EXTENSION, entry.parent.name, folder))
    return items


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
