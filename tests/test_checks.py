"""Fixture tests for scripts/check_items.py, check_playbooks.py and check_versions.py.

tests/fixtures/base/ is a valid plugin tree. Each case folder is an overlay on
it. A `fail-*` case has an expect.txt whose every line must appear in some
error; a `pass-*` case must produce no errors.

Version cases hold `base/` (overlay for the base commit, optional), `head/`
(overlay for the PR commit) and `DELETE` (paths removed in the PR commit).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

import check_items
import check_playbooks
import check_versions

FIXTURES = Path(__file__).parent / "fixtures"
BASE = FIXTURES / "base"
REPO_ROOT = Path(__file__).parent.parent


def cases(kind: str) -> list[Path]:
    return sorted(p for p in (FIXTURES / kind).iterdir() if p.is_dir())


def overlay(src: Path, dest: Path, skip: tuple[str, ...] = ()) -> None:
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if rel.parts[0] in skip:
            continue
        target = dest / rel
        if path.is_dir():
            if not target.exists():
                target.mkdir()
        else:
            shutil.copyfile(path, target)


def expected(case: Path) -> list[str]:
    expect = case / "expect.txt"
    if not expect.exists():
        return []
    return [line for line in expect.read_text(encoding="utf-8").splitlines() if line.strip()]


def assert_outcome(case: Path, errors: list[str]) -> None:
    want = expected(case)
    if case.name.startswith("pass-"):
        assert not want, f"{case.name}: pass cases have no expect.txt"
        assert errors == [], f"{case.name} should pass, got:\n" + "\n".join(errors)
        return
    assert case.name.startswith("fail-"), f"{case.name}: name must start with pass- or fail-"
    assert want, f"{case.name}: fail cases need an expect.txt"
    assert errors, f"{case.name} should fail but passed"
    for line in want:
        assert any(line in e for e in errors), f"{case.name}: no error contains {line!r}; got:\n" + "\n".join(errors)


def tree_for(case: Path, tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(BASE, root)
    overlay(case, root, skip=("expect.txt",))
    return root


def test_base_fixture_is_clean():
    assert check_items.run(BASE) == []
    assert check_playbooks.run(BASE) == []


@pytest.mark.parametrize("case", cases("items"), ids=lambda p: p.name)
def test_check_items(case: Path, tmp_path: Path):
    assert_outcome(case, check_items.run(tree_for(case, tmp_path)))


@pytest.mark.parametrize("case", cases("playbooks"), ids=lambda p: p.name)
def test_check_playbooks(case: Path, tmp_path: Path):
    assert_outcome(case, check_playbooks.run(tree_for(case, tmp_path)))


GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "kyber-tests",
    "GIT_AUTHOR_EMAIL": "kyber-tests@example.invalid",
    "GIT_COMMITTER_NAME": "kyber-tests",
    "GIT_COMMITTER_EMAIL": "kyber-tests@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


def git(repo: Path, *args: str) -> None:
    subprocess.check_output(["git", *args], cwd=repo, env=GIT_ENV, stderr=subprocess.STDOUT)


def pr_repo(case: Path, tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    shutil.copytree(BASE, repo)
    if (case / "base").is_dir():
        overlay(case / "base", repo)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "pr")
    if (case / "head").is_dir():
        overlay(case / "head", repo)
    if (case / "DELETE").exists():
        for rel in (case / "DELETE").read_text(encoding="utf-8").split():
            (repo / rel).unlink()
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "pr")
    return repo


@pytest.mark.parametrize("case", cases("versions"), ids=lambda p: p.name)
def test_check_versions(case: Path, tmp_path: Path):
    report = check_versions.check(pr_repo(case, tmp_path), "main")
    assert_outcome(case, report.errors)


def test_check_versions_no_changes(tmp_path: Path):
    empty = tmp_path / "empty-case"
    empty.mkdir()
    assert check_versions.check(pr_repo(empty, tmp_path), "main").errors == []


@pytest.mark.parametrize(
    "old, new, level",
    [
        ((0, 3, 0), (0, 3, 1), check_versions.PATCH),
        ((0, 3, 0), (0, 4, 0), check_versions.MINOR),
        ((0, 3, 9), (1, 0, 0), check_versions.MAJOR),
        ((0, 3, 0), (0, 3, 0), 0),
        ((0, 3, 1), (0, 3, 0), 0),
    ],
)
def test_bump_level(old, new, level):
    assert check_versions.bump_level(old, new) == level


def test_repo_items_and_playbooks_pass():
    assert check_items.run(REPO_ROOT) == []
    assert check_playbooks.run(REPO_ROOT) == []
