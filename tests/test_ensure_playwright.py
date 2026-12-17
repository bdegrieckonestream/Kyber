"""Tests for skills/kyber/scripts/ensure_playwright.sh and .ps1, with a stub npm so no test needs the network."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "skills" / "kyber" / "scripts"
pwsh = shutil.which("pwsh")

pytestmark = pytest.mark.skipif(shutil.which("node") is None or shutil.which("npm") is None, reason="needs node and npm")

SHELLS = [
    pytest.param(["bash", str(SCRIPTS / "ensure_playwright.sh")], {"dir": "--dir", "check": "--check"}, id="bash"),
    pytest.param(
        [pwsh or "pwsh", "-NoProfile", "-File", str(SCRIPTS / "ensure_playwright.ps1")],
        {"dir": "-Dir", "check": "-Check"},
        id="pwsh",
        marks=pytest.mark.skipif(pwsh is None, reason="needs pwsh"),
    ),
]


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    environment = dict(os.environ)
    environment["KYBER_PLAYWRIGHT_HOME"] = str(tmp_path / "cache")
    return environment


def stub_npm(tmp_path: Path, env: dict[str, str], *lines: str) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    npm = bin_dir / "npm"
    npm.write_text("#!/bin/sh\n" + "".join(f'echo "{line}"\n' for line in lines) + "exit 1\n")
    npm.chmod(0o755)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"


def run(cmd: list[str], flags: dict[str, str], repo: Path, env: dict[str, str], *extra: str) -> subprocess.CompletedProcess:
    args = [*cmd, flags["dir"], str(repo), *(flags[e] for e in extra)]
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env=env, timeout=120)


@pytest.mark.parametrize("cmd,flags", SHELLS)
def test_check_reports_missing_package_and_installs_nothing(cmd, flags, tmp_path, env):
    repo = tmp_path / "repo"
    repo.mkdir()
    result = run(cmd, flags, repo, env, "check")
    assert result.returncode == 1, result.stdout
    assert "FAIL  package" in result.stdout and "@playwright/test latest is not installed" in result.stdout
    assert "Not ready" in result.stdout
    assert not (tmp_path / "cache").exists()
    assert list(repo.iterdir()) == []


@pytest.mark.parametrize("cmd,flags", SHELLS)
def test_prefers_the_version_in_the_repos_lockfile(cmd, flags, tmp_path, env):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "package.json").write_text(json.dumps({"devDependencies": {"@playwright/test": "^1.50.0"}}))
    (repo / "package-lock.json").write_text(json.dumps({"packages": {"node_modules/@playwright/test": {"version": "1.52.3"}}}))
    result = run(cmd, flags, repo, env, "check")
    assert result.returncode == 1
    assert "@playwright/test 1.52.3 is not installed" in result.stdout


@pytest.mark.parametrize("cmd,flags", SHELLS)
def test_falls_back_to_the_package_json_pin(cmd, flags, tmp_path, env):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "package.json").write_text(json.dumps({"devDependencies": {"playwright": "1.49.0"}}))
    result = run(cmd, flags, repo, env, "check")
    assert "playwright 1.49.0 is not installed" in result.stdout


@pytest.mark.parametrize("cmd,flags", SHELLS)
def test_uses_the_copy_installed_in_the_repo(cmd, flags, tmp_path, env):
    repo = tmp_path / "repo"
    pkg = repo / "node_modules" / "@playwright" / "test"
    pkg.mkdir(parents=True)  # pragma: allowlist secret
    (pkg / "package.json").write_text(json.dumps({"name": "@playwright/test", "version": "9.9.9"}))
    result = run(cmd, flags, repo, env, "check")
    assert f"OK    package              @playwright/test 9.9.9 in {repo}" in result.stdout


@pytest.mark.parametrize(
    "cmd,flags,npm_output,reason",
    [
        (*s.values, ["npm error code ENOTFOUND", "npm error getaddrinfo ENOTFOUND registry.npmjs.org"], "no network")
        for s in SHELLS
    ]
    + [(*s.values, ["npm error code EACCES", "npm error permission denied"], "no permission") for s in SHELLS],
    ids=["bash-network", "pwsh-network", "bash-permission", "pwsh-permission"],
)
def test_a_failed_install_says_why_and_leaves_the_repo_alone(cmd, flags, npm_output, reason, tmp_path, env):
    if "pwsh" in cmd[0] and pwsh is None:
        pytest.skip("needs pwsh")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "package.json").write_text(json.dumps({"devDependencies": {"@playwright/test": "1.64.1"}}))
    stub_npm(tmp_path, env, *npm_output)
    result = run(cmd, flags, repo, env)
    assert result.returncode == 1, result.stdout
    assert "installing @playwright/test@1.64.1 (the repo's pin)" in result.stdout
    assert f"npm could not install @playwright/test@1.64.1: {reason}" in result.stdout
    assert npm_output[0] in result.stdout
    assert "do not skip the proof" in result.stdout
    assert sorted(p.name for p in repo.iterdir()) == ["package.json"]
