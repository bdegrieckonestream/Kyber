"""Tests for scripts/environments/forecast-react/setup-windows.ps1, the Forecast React Windows environment's setup.
It installs machine-wide software, so only what is safe anywhere is tested: it parses, and off Windows it stops
before doing anything."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "environments" / "forecast-react" / "setup-windows.ps1"
pwsh = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(pwsh is None, reason="needs pwsh")


def test_the_script_parses():
    check = f"$e = $null; [System.Management.Automation.Language.Parser]::ParseFile('{SCRIPT}', [ref]$null, [ref]$e) | Out-Null; $e.Count"
    result = subprocess.run([pwsh, "-NoProfile", "-Command", check], capture_output=True, text=True, timeout=60)  # pragma: allowlist secret
    assert result.stdout.strip() == "0", result.stdout + result.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="checks the non-Windows guard")
@pytest.mark.parametrize("phase", ["install", "start", "check"])
def test_off_windows_it_stops_before_doing_anything(tmp_path, phase):
    result = subprocess.run(
        [pwsh, "-NoProfile", "-File", str(SCRIPT), "-Phase", phase, "-Repos", str(tmp_path), "-Tools", str(tmp_path / "tools")],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60,  # pragma: allowlist secret
    )
    assert result.returncode == 1 and "runs only on Windows" in result.stdout
    assert list(tmp_path.iterdir()) == []
