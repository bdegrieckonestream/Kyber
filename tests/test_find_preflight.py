"""Tests for skills/os-test-ui/scripts/find_preflight.ps1: where a copy of os-test-ui finds Kyber's Playwright preflight."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
pwsh = shutil.which("pwsh")

pytestmark = pytest.mark.skipif(pwsh is None, reason="needs pwsh")


def kyber_skill(folder: Path) -> Path:
    scripts = folder / "scripts"
    scripts.mkdir(parents=True)
    for name in ("ensure_playwright.ps1", "ensure_playwright.sh"):
        (scripts / name).write_text("")
    return folder


def copy_of_os_test_ui(skills: Path) -> Path:
    dest = skills / "os-test-ui" / "scripts"
    dest.mkdir(parents=True)
    shutil.copy(ROOT / "skills" / "os-test-ui" / "scripts" / "find_preflight.ps1", dest)
    return dest / "find_preflight.ps1"


def run(script: Path, kyber_home: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, KYBER_HOME=str(kyber_home))
    return subprocess.run(
        [pwsh, "-NoProfile", "-File", str(script), *args],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env=env, timeout=60,
    )


def test_in_the_plugin_finds_the_kyber_skill_beside_it(tmp_path):
    result = run(ROOT / "skills" / "os-test-ui" / "scripts" / "find_preflight.ps1", tmp_path / "no-home")
    assert result.returncode == 0, result.stdout
    assert Path(result.stdout.strip()) == (ROOT / "skills" / "kyber" / "scripts" / "ensure_playwright.ps1").resolve()


def test_the_kyber_argument_wins(tmp_path):
    script = copy_of_os_test_ui(tmp_path / "layer" / "skills")
    given = kyber_skill(tmp_path / "given")
    kyber_skill(tmp_path / "home" / "kyber" / "skills" / "kyber")
    result = run(script, tmp_path / "home", "-Kyber", str(given), "-Shell", "sh")
    assert result.returncode == 0, result.stdout
    assert Path(result.stdout.strip()) == (given / "scripts" / "ensure_playwright.sh").resolve()


def test_a_layer_copy_falls_back_to_the_kyber_clone_and_ignores_an_unfilled_placeholder(tmp_path):
    script = copy_of_os_test_ui(tmp_path / "layer" / "skills")
    clone = kyber_skill(tmp_path / "home" / "kyber" / "skills" / "kyber")
    result = run(script, tmp_path / "home", "-Kyber", "<kyber>")
    assert result.returncode == 0, result.stdout
    assert Path(result.stdout.strip()) == (clone / "scripts" / "ensure_playwright.ps1").resolve()


def test_no_kyber_anywhere_names_every_folder_it_looked_in(tmp_path):
    script = copy_of_os_test_ui(tmp_path / "layer" / "skills")
    result = run(script, tmp_path / "home", "-Kyber", str(tmp_path / "missing"))
    assert result.returncode == 1
    assert result.stdout.startswith("FAIL  playwright preflight")
    for looked in (tmp_path / "missing", tmp_path / "layer" / "skills" / "kyber", tmp_path / "home" / "kyber" / "skills" / "kyber"):
        assert str(looked) in result.stdout
    assert "Install Kyber" in result.stdout
