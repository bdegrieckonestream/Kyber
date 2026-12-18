"""Tests for skills/os-test-ui/scripts/write_npmrc.ps1 and .sh, which write Synapse's @onestack feed credential."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "skills" / "os-test-ui" / "scripts"
pwsh = shutil.which("pwsh")
bash = shutil.which("bash")

SHELLS = [
    pytest.param(
        [bash or "bash", str(SCRIPTS / "write_npmrc.sh")], "--force", id="bash",
        marks=pytest.mark.skipif(bash is None or os.name == "nt", reason="needs a POSIX bash"),
    ),
    pytest.param(
        [pwsh or "pwsh", "-NoProfile", "-File", str(SCRIPTS / "write_npmrc.ps1"), "-Path"], "-Force", id="pwsh",
        marks=pytest.mark.skipif(pwsh is None, reason="needs pwsh"),
    ),
]
ADO = "ado-pat-value-1"  # pragma: allowlist secret
XPF = "xpf-pat-value-2"  # pragma: allowlist secret


def run(shell: list[str], npmrc: Path, extra: list[str] | None = None, **pats: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("AZURE_DEV_OPS_PAT", "XPF_PACKAGE_PAT")}
    env.update(pats)
    return subprocess.run([*shell, str(npmrc), *(extra or [])], env=env, capture_output=True, text=True, timeout=60)  # pragma: allowlist secret


def password(npmrc: Path) -> str:
    line = next(l for l in npmrc.read_text().splitlines() if ":_password=" in l)
    return base64.b64decode(line.split("=", 1)[1]).decode()


@pytest.mark.parametrize("shell,force", SHELLS)
def test_azure_dev_ops_pat_wins_and_its_value_is_never_printed(tmp_path, shell, force):
    npmrc = tmp_path / ".npmrc"
    result = run(shell, npmrc, AZURE_DEV_OPS_PAT=ADO, XPF_PACKAGE_PAT=XPF)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "from AZURE_DEV_OPS_PAT" in result.stdout
    assert password(npmrc) == ADO
    assert npmrc.read_text().startswith("@onestack:registry=https://pkgs.dev.azure.com/AIOperationalAnalytics/")
    assert ADO not in result.stdout + result.stderr


@pytest.mark.parametrize("shell,force", SHELLS)
def test_without_azure_dev_ops_pat_it_falls_back_to_xpf_package_pat(tmp_path, shell, force):
    npmrc = tmp_path / ".npmrc"
    result = run(shell, npmrc, XPF_PACKAGE_PAT=XPF)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "from XPF_PACKAGE_PAT" in result.stdout
    assert password(npmrc) == XPF
    assert XPF not in result.stdout + result.stderr


@pytest.mark.parametrize("shell,force", SHELLS)
def test_with_neither_pat_it_fails_naming_both_and_writes_nothing(tmp_path, shell, force):
    npmrc = tmp_path / ".npmrc"
    result = run(shell, npmrc)
    assert result.returncode == 1
    assert result.stdout.startswith("FAIL") and "AZURE_DEV_OPS_PAT" in result.stdout and "XPF_PACKAGE_PAT" in result.stdout
    assert "team or environment secret" in result.stdout
    assert not npmrc.exists()


@pytest.mark.parametrize("shell,force", SHELLS)
def test_an_existing_npmrc_is_kept_unless_forced(tmp_path, shell, force):
    npmrc = tmp_path / ".npmrc"
    npmrc.write_text("mine\n")
    kept = run(shell, npmrc, AZURE_DEV_OPS_PAT=ADO)
    assert kept.returncode == 0 and "present" in kept.stdout
    assert npmrc.read_text() == "mine\n"
    forced = run(shell, npmrc, [force], XPF_PACKAGE_PAT=XPF)
    assert forced.returncode == 0, forced.stdout + forced.stderr
    assert password(npmrc) == XPF
