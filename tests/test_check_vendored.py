"""Tests for scripts/check_vendored.py against a small fake upstream tree."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

import check_vendored

REPO = "https://github.com/example/upstream"
COMMIT = "a" * 40
KEY = f"{REPO}@{COMMIT}"

UPSTREAM_SKILL = '---\nname: tool\ndescription: "Use a tool."\npaths: ["**/*.ts"]\n---\n\n# tool\n\nBody.\n'
UPSTREAM_ROUTER = "---\nname: router\ndescription: Routes.\n---\n\nOpen `playbooks/<title>.md`.\n"
UPSTREAM_PLAYBOOK = "### Feature\n\n1. Trace the subsystem.\n"


def metadata(path: str, version: str = "1", extra: str = "") -> str:
    return (
        "metadata:\n"
        f'  kyber-version: "{version}"\n'
        "  origin: pstack\n"
        f"  upstream-repo: {REPO}\n"
        f"  upstream-path: {path}\n"
        f"{extra}"
        f"  upstream-commit: {COMMIT}\n"
    )


def with_metadata(upstream: str, path: str) -> str:
    end = upstream.index("\n---\n", 3) + 1
    return upstream[:end] + metadata(path) + upstream[end:]


def write(path: Path, text: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)


@pytest.fixture
def trees(tmp_path: Path) -> tuple[Path, Path]:
    up, root = tmp_path / "upstream", tmp_path / "repo"
    write(up / "p/skills/tool/SKILL.md", UPSTREAM_SKILL)
    write(up / "p/skills/tool/scripts/run.sh", "#!/bin/sh\necho hi\n", 0o755)
    write(up / "p/skills/router/SKILL.md", UPSTREAM_ROUTER)
    write(up / "p/skills/router/playbooks/feature.md", UPSTREAM_PLAYBOOK)

    write(root / "skills/tool/SKILL.md", with_metadata(UPSTREAM_SKILL, "p/skills/tool"))
    write(root / "skills/tool/scripts/run.sh", "#!/bin/sh\necho hi\n", 0o755)
    write(root / "skills/router/SKILL.md", with_metadata(UPSTREAM_ROUTER, "p/skills/router"))
    write(
        root / "skills/router/playbooks/feature/PLAYBOOK.md",
        '---\nname: feature\ndescription: "new behavior."\n'
        + metadata("p/skills/router/playbooks/feature.md")
        + "---\n\n"
        + UPSTREAM_PLAYBOOK,
    )
    return up, root


def run(root: Path, up: Path) -> list[str]:
    return check_vendored.run(root, {KEY: up})


def test_untouched_copy_passes(trees):
    up, root = trees
    assert run(root, up) == []


@pytest.mark.parametrize(
    "path, edit, want",
    [
        ("skills/tool/SKILL.md", lambda t: t.replace("Body.", "Edited."), "body differs"),
        ("skills/tool/SKILL.md", lambda t: t.replace('"Use a tool."', '"Use it."'), "frontmatter differs"),
        ("skills/tool/scripts/run.sh", lambda t: t + "echo more\n", "run.sh differs"),
        ("skills/router/playbooks/feature/PLAYBOOK.md", lambda t: t.replace("Trace", "Map"), "body differs"),
        ("skills/router/playbooks/feature/PLAYBOOK.md", lambda t: t.replace("name: feature\n", "name: feature\ntags: x\n"), "adds more than name"),
    ],
)
def test_content_edit_fails(trees, path, edit, want):
    up, root = trees
    target = root / path
    target.write_text(edit(target.read_text(encoding="utf-8")), encoding="utf-8")
    errors = run(root, up)
    assert any(want in e for e in errors), errors


def test_extra_missing_and_mode_changes_fail(trees):
    up, root = trees
    write(root / "skills/tool/notes.md", "mine\n")
    (root / "skills/tool/scripts/run.sh").chmod(0o644)
    write(up / "p/skills/router/references/extra.md", "upstream only\n")
    write(root / "skills/router/playbooks/feature/local-addendum.md", "tweak\n")
    errors = "\n".join(run(root, up))
    assert "file notes.md is not in upstream" in errors
    assert "run.sh executable bit differs" in errors
    assert "missing upstream file references/extra.md" in errors
    assert "local-addendum.md" in errors


def test_v2_and_personal_items_are_skipped(trees):
    up, root = trees
    skill = root / "skills/tool/SKILL.md"
    skill.write_text(skill.read_text(encoding="utf-8").replace('"1"', '"2"').replace("Body.", "Ours."), encoding="utf-8")
    write(root / "skills/mine/SKILL.md", '---\nname: mine\ndescription: x\nmetadata:\n  kyber-version: "1"\n  origin: personal\n---\n')
    assert run(root, up) == []


def test_upstream_metadata_and_rename_are_kept(trees):
    up, root = trees
    write(up / "p/skills/orig/SKILL.md", "---\nname: orig\ndescription: d\nmetadata:\n  author: someone\n---\n\nBody.\n")
    write(
        root / "skills/renamed/SKILL.md",
        "---\nname: renamed\ndescription: d\n"
        + metadata("p/skills/orig", extra="  upstream-name: orig\n").replace("metadata:\n", "metadata:\n  author: someone\n")
        + "---\n\nBody.\n",
    )
    assert run(root, up) == []
