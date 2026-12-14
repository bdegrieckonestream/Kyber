"""Check that every skill, playbook and extension skill carries complete origin metadata.

Usage: python scripts/check_items.py [--root DIR]

Rules (design section 8):
- the file starts with YAML frontmatter holding `name` (equal to the folder
  name), a non-empty `description` and a `metadata` mapping;
- kyber's metadata keys (kyber-version, origin, upstream-*) are strings;
  other keys an upstream skill ships, such as a nested `credits` map, are
  left as written;
- Cursor's skill limits (its Customize > Skills shows a warning past them, and
  the Agent Skills spec sets them): `name` at most 64 characters,
  `description` at most 1024 characters, and a skill body of about 5,000 tokens
  at most. The body is estimated at 4 characters a token and held to 4,500, so
  the estimate's error can't tip a skill over Cursor's line;
- `metadata.kyber-version` is a quoted positive integer, e.g. "1";
- `metadata.origin` is pstack, matt or kyber; kyber items are authored here.
  Team and personal items live in layers outside the base plugin (ADR-0006);
- unless origin is kyber: `upstream-repo` (https URL), `upstream-path` and
  `upstream-commit` (full 40-character SHA) are present;
- kyber items carry no upstream-* keys;
- `upstream-name`, when present, differs from `name` (it records a rename);
- `metadata.deprecated`, when present, reads "YYYY-MM-DD: <reason>"; the
  item stays installed and enabled until a person removes it;
- playbooks use the folder layout playbooks/<name>/PLAYBOOK.md, and a
  playbook name is used by one router only, since `disabled.playbooks` and
  CHANGELOG lines name playbooks without their router;
- an extension skill lives at extensions/base/<base>/SKILL.md, has
  `metadata.extends` equal to <base>, naming a skill in skills/, and origin
  kyber.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from kyber_items import BASE_OWNER, EXTENSION, PLAYBOOK, SKILL, FrontmatterError, ItemRef, body, discover, parse_frontmatter

ORIGINS = ("pstack", "matt", "kyber")
LOCAL_ORIGINS = ("kyber",)
UPSTREAM_REQUIRED = ("upstream-repo", "upstream-path", "upstream-commit")
UPSTREAM_KEYS = UPSTREAM_REQUIRED + ("upstream-name",)
KYBER_KEYS = ("kyber-version", "origin", "extends", "deprecated") + UPSTREAM_KEYS
SHA = re.compile(r"[0-9a-f]{40}")
DEPRECATED = re.compile(r"\d{4}-\d{2}-\d{2}: \S.*")
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = 1024
MAX_BODY_TOKENS = 4500
CHARS_PER_TOKEN = 4


def check_item(root: Path, item: ItemRef) -> list[str]:
    path = root / item.entry
    text = path.read_text(encoding="utf-8")
    try:
        fm = parse_frontmatter(text)
    except FrontmatterError as exc:
        return [str(exc)]

    errors: list[str] = []
    name = fm.get("name")
    if name != item.name:
        errors.append(f"name is {name!r}, expected the folder name {item.name!r}")
    elif not NAME.fullmatch(name):
        errors.append(f"name {name!r} must be lowercase letters, digits and hyphens")
    description = fm.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("description is missing or empty")
    elif item.kind == SKILL and len(description) > MAX_DESCRIPTION_CHARS:
        errors.append(f"description is {len(description)} characters; Cursor flags more than {MAX_DESCRIPTION_CHARS}")
    if item.kind == SKILL:
        if isinstance(name, str) and len(name) > MAX_NAME_CHARS:
            errors.append(f"name is {len(name)} characters; Cursor flags more than {MAX_NAME_CHARS}")
        tokens = -(-len(body(text)) // CHARS_PER_TOKEN)
        if tokens > MAX_BODY_TOKENS:
            errors.append(
                f"body is about {tokens} tokens; Cursor flags a skill body over about 5,000 and Kyber's limit is {MAX_BODY_TOKENS}. "
                "Move reference text into a file in the skill folder and link it"
            )

    metadata = fm.get("metadata")
    if metadata is None:
        return errors + ["metadata is missing (needs kyber-version and origin)"]
    if not isinstance(metadata, dict):
        return errors + ["metadata must be a mapping"]
    for key in KYBER_KEYS:
        if key in metadata and not isinstance(metadata[key], str):
            errors.append(f"metadata.{key} must be a quoted string, got {metadata[key]!r}")

    version = metadata.get("kyber-version")
    if version is None:
        errors.append("metadata.kyber-version is missing")
    elif isinstance(version, str) and not (version.isdigit() and int(version) >= 1):
        errors.append(f"metadata.kyber-version {version!r} must be a positive integer string like \"1\"")

    deprecated = metadata.get("deprecated")
    if isinstance(deprecated, str) and not DEPRECATED.fullmatch(deprecated):
        errors.append(f"metadata.deprecated {deprecated!r} must read \"YYYY-MM-DD: <reason>\"")

    origin = metadata.get("origin")
    if origin is None:
        errors.append("metadata.origin is missing")
        return errors
    if origin not in ORIGINS:
        errors.append(f"metadata.origin {origin!r} must be one of {', '.join(ORIGINS)}")
        return errors

    if item.kind == EXTENSION:
        errors += check_extension(root, item, metadata)
    elif "extends" in metadata:
        errors.append("metadata.extends is set, but only extensions/<owner>/<base>/SKILL.md may extend a skill")

    if origin in LOCAL_ORIGINS:
        for key in UPSTREAM_KEYS:
            if key in metadata:
                errors.append(f"metadata.{key} is set but origin is {origin}")
        return errors

    for key in UPSTREAM_REQUIRED:
        if not metadata.get(key):
            errors.append(f"metadata.{key} is missing (required when origin is {origin})")
    repo = metadata.get("upstream-repo")
    if isinstance(repo, str) and repo and not repo.startswith("https://"):
        errors.append(f"metadata.upstream-repo {repo!r} must be an https URL")
    commit = metadata.get("upstream-commit")
    if isinstance(commit, str) and commit and not SHA.fullmatch(commit):
        errors.append(f"metadata.upstream-commit {commit!r} must be a full 40-character lowercase SHA")
    if "upstream-name" in metadata and metadata["upstream-name"] == name:
        errors.append("metadata.upstream-name equals name; set it only when the item was renamed")
    return errors


def check_extension(root: Path, item: ItemRef, metadata: dict) -> list[str]:
    errors: list[str] = []
    if item.owner != BASE_OWNER:
        errors.append(
            f"extensions/{item.owner}/ is not allowed: the base plugin ships only extensions/{BASE_OWNER}/; "
            "team extensions go in a layer, personal ones in ~/.kyber/extensions/"
        )
    if metadata.get("origin") != "kyber":
        errors.append(f"metadata.origin is {metadata.get('origin')!r}; an extension in the base plugin must use origin kyber")
    extends = metadata.get("extends")
    if extends is None:
        errors.append(f"metadata.extends is missing; set it to the base skill {item.name!r}")
    elif extends != item.name:
        errors.append(f"metadata.extends is {extends!r}, expected the folder name {item.name!r}")
    elif not (root / "skills" / item.name / "SKILL.md").is_file():
        errors.append(f"metadata.extends names {item.name!r}, but skills/{item.name}/SKILL.md does not exist")
    return errors


def flat_playbooks(root: Path) -> list[str]:
    return sorted(
        p.relative_to(root).as_posix() for p in (root / "skills").glob("*/playbooks/*.md")
    )


def duplicate_playbooks(items: list[ItemRef]) -> list[str]:
    folders: dict[str, list[str]] = {}
    for item in items:
        if item.kind == PLAYBOOK:
            folders.setdefault(item.name, []).append(item.folder)
    return [
        f"playbook name {name!r} is used by more than one router: {', '.join(paths)}; rename one"
        for name, paths in sorted(folders.items())
        if len(paths) > 1
    ]


def run(root: Path) -> list[str]:
    problems: list[str] = []
    items = discover(root)
    for item in items:
        for error in check_item(root, item):
            problems.append(f"{item.entry}: {error}")
    for path in flat_playbooks(root):
        problems.append(f"{path}: playbooks must live in their own folder as playbooks/<name>/PLAYBOOK.md")
    problems += duplicate_playbooks(items)
    count = {kind: sum(1 for i in items if i.kind == kind) for kind in (SKILL, PLAYBOOK, EXTENSION)}
    print(
        f"check_items: {count[SKILL]} skills, {count[PLAYBOOK]} playbooks, "
        f"{count[EXTENSION]} extensions checked"
    )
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
