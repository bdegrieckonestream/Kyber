"""Check item versions, the plugin SemVer bump and the CHANGELOG against a base ref.

Usage: python scripts/check_versions.py --base origin/main [--repo DIR]

Compares HEAD with its merge base against --base (design section 8):

1. Every changed item (skill folder or playbook folder) has a higher
   `kyber-version` than at the base. Added items need no base version.
2. Any change bumps `.cursor-plugin/plugin.json` by at least the level the
   change requires:
   - major: a change under a router skill (`kyber`, or a skill folder
     holding playbooks/), or a `config/schema.json` schemaVersion change;
   - minor: an added, removed or changed playbook, an added or removed skill
     or extension skill, any other `config/schema.json` change;
   - patch: a changed skill or extension skill, or any change outside items.
   Records (feedback/ and usage/) are data, not plugin behavior: a change
   that touches only records needs no bump and no CHANGELOG section.
   While the base is below 1.0.0, a minor bump satisfies a major requirement
   (SemVer 0.y.z: breaking changes bump the minor).
3. `CHANGELOG.md` has a `## <new version>` section with one line per changed
   item, e.g. "- playbook `feature` v1 → v2: ...", "- skill `foo` v1: added",
   "- skill `bar` removed", "- extension `kyber/pr` v1 → v2: ...".
4. A changed playbook whose body changed but whose `description` did not has
   "description still accurate" in its CHANGELOG line. Upstream re-syncs
   (a changed `metadata.upstream-commit`) are exempt.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from kyber_items import (
    EXTENSION,
    PLAYBOOK,
    ROUTER,
    SKILL,
    FrontmatterError,
    ItemRef,
    body,
    item_for_path,
    kyber_version,
    parse_frontmatter,
)

PLUGIN_JSON = ".cursor-plugin/plugin.json"
CHANGELOG = "CHANGELOG.md"
SCHEMA = "config/schema.json"
RECORDS = ("feedback/", "usage/")

PATCH, MINOR, MAJOR = 1, 2, 3
LEVEL_NAMES = {0: "none", PATCH: "patch", MINOR: "minor", MAJOR: "major"}
SEMVER = re.compile(r"(\d+)\.(\d+)\.(\d+)")
DESCRIPTION_OK = re.compile(r"description still accurate", re.I)


class Git:
    def __init__(self, repo: Path):
        self.repo = repo

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], cwd=self.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8"
        )

    def run(self, *args: str) -> str:
        result = self._git(*args)
        if result.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return result.stdout

    def show(self, rev: str, path: str) -> str | None:
        result = self._git("show", f"{rev}:{path}")
        return result.stdout if result.returncode == 0 else None

    def tree(self, rev: str) -> set[str]:
        return set(self.run("ls-tree", "-r", "--name-only", rev).splitlines())


@dataclass
class Requirement:
    level: int
    reason: str


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    requirements: list[Requirement] = field(default_factory=list)
    changelog_lines: list[tuple[ItemRef, str | None]] = field(default_factory=list)
    stale_descriptions: list[ItemRef] = field(default_factory=list)

    def need(self, level: int, reason: str) -> None:
        self.requirements.append(Requirement(level, reason))

    @property
    def level(self) -> int:
        return max((r.level for r in self.requirements), default=0)


def parse_semver(value: object) -> tuple[int, int, int] | None:
    if isinstance(value, str):
        match = SEMVER.fullmatch(value)
        if match:
            return tuple(int(x) for x in match.groups())  # type: ignore[return-value]
    return None


def bump_level(old: tuple[int, int, int], new: tuple[int, int, int]) -> int:
    if new <= old:
        return 0
    if new[0] > old[0]:
        return MAJOR
    if new[1] > old[1]:
        return MINOR
    return PATCH


def plugin_version(text: str | None) -> str | None:
    if text is None:
        return None
    try:
        return json.loads(text).get("version")
    except (json.JSONDecodeError, AttributeError):
        return None


def schema_version(text: str | None) -> object:
    if text is None:
        return None
    try:
        return json.loads(text).get("properties", {}).get("schemaVersion", {}).get("const")
    except (json.JSONDecodeError, AttributeError):
        return None


def item_version(git: Git, rev: str, item: ItemRef) -> tuple[int | None, str | None]:
    text = git.show(rev, item.entry)
    if text is None:
        return None, f"{item.entry} not found at {rev}"
    try:
        return kyber_version(parse_frontmatter(text)), None
    except FrontmatterError as exc:
        return None, f"{item.entry} at {rev[:12]}: {exc}"


def description_may_be_stale(git: Git, base: str, head: str, item: ItemRef) -> bool:
    """True when a playbook's body changed but its description did not, outside an upstream re-sync."""
    old_text, new_text = git.show(base, item.entry), git.show(head, item.entry)
    if old_text is None or new_text is None or body(old_text) == body(new_text):
        return False
    try:
        old, new = parse_frontmatter(old_text), parse_frontmatter(new_text)
    except FrontmatterError:
        return False
    if old.get("description") != new.get("description"):
        return False
    return upstream_commit(old) == upstream_commit(new)


def upstream_commit(frontmatter: dict) -> object:
    metadata = frontmatter.get("metadata")
    return metadata.get("upstream-commit") if isinstance(metadata, dict) else None


def changelog_section(text: str, version: str) -> str | None:
    match = re.search(rf"^## {re.escape(version)}[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1) if match else None


def check_items(git: Git, base: str, head: str, paths: list[str], report: Report) -> None:
    base_tree, head_tree = git.tree(base), git.tree(head)
    routers = {ROUTER} | {
        p.split("/")[1]
        for p in base_tree | head_tree
        if p.startswith("skills/") and len(p.split("/")) > 3 and p.split("/")[2] == "playbooks"
    }
    items: dict[ItemRef, list[str]] = {}
    for path in paths:
        ref = item_for_path(path)
        if ref is not None:
            items.setdefault(ref, []).append(path)

    for item in sorted(items, key=lambda i: i.folder):
        in_base, in_head = item.entry in base_tree, item.entry in head_tree
        router = item.kind == SKILL and item.name in routers
        if router:
            level, why = MAJOR, "router changed"
        elif item.kind == PLAYBOOK:
            level, why = MINOR, "playbook changed"
        elif item.kind == EXTENSION:
            level, why = PATCH, "extension changed"
        else:
            level, why = PATCH, "skill changed"

        if not in_base and not in_head:
            report.errors.append(f"{item.folder}: files changed but the folder has no {Path(item.entry).name}")
            continue
        if in_base and not in_head:
            report.need(max(level, MINOR), f"{item} removed" + (" (router)" if router else ""))
            report.changelog_lines.append((item, None))
            continue
        head_v, err = item_version(git, head, item)
        if head_v is None:
            report.errors.append(err or f"{item.entry}: metadata.kyber-version is missing or not a positive integer string")
            continue
        if not in_base:
            report.need(max(level, MINOR), f"{item} added" + (" (router)" if router else ""))
            report.changelog_lines.append((item, f"v{head_v}"))
            continue
        base_v, _ = item_version(git, base, item)
        base_v = base_v or 0
        if head_v <= base_v:
            report.errors.append(
                f"{item} changed but kyber-version is still {head_v} (base {base_v}); "
                f"set metadata.kyber-version to \"{base_v + 1}\" in {item.entry}"
            )
        report.need(level, f"{why}: {item} v{base_v} → v{head_v}")
        report.changelog_lines.append((item, f"v{head_v}"))
        if item.kind == PLAYBOOK and description_may_be_stale(git, base, head, item):
            report.stale_descriptions.append(item)


def check(repo: Path, base_ref: str) -> Report:
    git = Git(repo)
    report = Report()
    head = git.run("rev-parse", "HEAD").strip()
    base = git.run("merge-base", base_ref, head).strip()
    changed = [line for line in git.run("diff", "--name-only", "--no-renames", base, head).splitlines() if line]
    if not changed:
        print("check_versions: no changes against base")
        return report

    item_paths = [p for p in changed if item_for_path(p) is not None]
    check_items(git, base, head, item_paths, report)

    if SCHEMA in changed:
        old, new = schema_version(git.show(base, SCHEMA)), schema_version(git.show(head, SCHEMA))
        if old != new:
            report.need(MAJOR, f"{SCHEMA} schemaVersion {old} → {new}")
        else:
            report.need(MINOR, f"{SCHEMA} changed")
    other = [p for p in changed if item_for_path(p) is None and p != SCHEMA and not p.startswith(RECORDS)]
    if other:
        report.need(PATCH, f"{len(other)} non-item file(s) changed")
    if not report.requirements and not report.errors:
        print(f"check_versions: {len(changed)} changed file(s), records only, no bump needed")
        return report

    base_version, head_version = plugin_version(git.show(base, PLUGIN_JSON)), plugin_version(git.show(head, PLUGIN_JSON))
    old, new = parse_semver(base_version), parse_semver(head_version)
    if new is None:
        report.errors.append(f"{PLUGIN_JSON} version {head_version!r} is not MAJOR.MINOR.PATCH")
        return report
    if old is None:
        report.errors.append(f"{PLUGIN_JSON} version at base {base_version!r} is not MAJOR.MINOR.PATCH")
        return report

    required = report.level
    effective = MINOR if required == MAJOR and old[0] == 0 else required
    got = bump_level(old, new)
    reasons = "; ".join(r.reason for r in report.requirements if r.level == required)
    if got == 0:
        report.errors.append(
            f"{PLUGIN_JSON} version {head_version} is not above base {base_version}; "
            f"this change needs a {LEVEL_NAMES[effective]} bump ({reasons})"
        )
    elif got < effective:
        report.errors.append(
            f"{PLUGIN_JSON} {base_version} → {head_version} is a {LEVEL_NAMES[got]} bump; "
            f"this change needs {LEVEL_NAMES[effective]} ({reasons})"
        )

    changelog = git.show(head, CHANGELOG) or ""
    section = changelog_section(changelog, head_version)
    if section is None:
        report.errors.append(f"{CHANGELOG} has no '## {head_version}' section")
    else:
        lines = [line.strip() for line in section.splitlines() if line.strip().startswith("- ")]
        for item, version in report.changelog_lines:
            prefix = f"- {item.kind} `{item.label}`"
            matching = [line for line in lines if line.startswith(prefix)]
            if version is None:
                ok = any(re.search(r"\bremoved\b", line, re.I) for line in matching)
                want = f"{prefix} removed"
            else:
                ok = any(re.search(rf"\b{re.escape(version)}\b", line) for line in matching)
                want = f"{prefix} ... {version}: <what changed>"
            if not ok:
                report.errors.append(f"{CHANGELOG} section {head_version} needs a line like '{want}'")
        for item in report.stale_descriptions:
            prefix = f"- {item.kind} `{item.label}`"
            if not any(line.startswith(prefix) and DESCRIPTION_OK.search(line) for line in lines):
                report.errors.append(
                    f"{item} body changed but its frontmatter description did not; update the description "
                    f"in {item.entry}, or add 'description still accurate' to its {CHANGELOG} line"
                )

    print(
        f"check_versions: {len(changed)} changed file(s), plugin {base_version} → {head_version}, "
        f"required {LEVEL_NAMES[required]}"
        + (" (minor while below 1.0.0)" if effective != required else "")
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main", help="base ref (default: origin/main)")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    args = parser.parse_args(argv)
    try:
        report = check(args.repo.resolve(), args.base)
    except RuntimeError as exc:
        print(f"error: {exc}")
        return 2
    for error in report.errors:
        print(f"error: {error}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
