"""Tests for skills/os-test-ui/scripts/check_setup.ps1's `gh upload` line: whether gh can attach screenshots and clips
to a PR, said before the run. gh is a stub; the other lines are not asserted."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

CHECK = Path(__file__).parent.parent / "skills" / "os-test-ui" / "scripts" / "check_setup.ps1"
pwsh = shutil.which("pwsh")

pytestmark = pytest.mark.skipif(pwsh is None or os.name == "nt", reason="needs pwsh and a POSIX shell for the gh stub")

GH_STUB = """#!/bin/sh
case "$1 $2" in
  "--version "*) echo "gh version 2.102.0 (2026-11-01)" ;;
  "auth status") exit 0 ;;
  "repo view") echo synapse ;;
  "api user") [ -n "$STUB_GH_LOGIN" ] || { echo "Resource not accessible by integration (HTTP 403)" >&2; exit 1; }; echo "$STUB_GH_LOGIN" ;;
  *) exit 1 ;;
esac
"""


def check(tmp_path: Path, login: str, cloud: bool, gh_token: bool) -> str:
    stubs = tmp_path / "stubs"
    stubs.mkdir(exist_ok=True)  # pragma: allowlist secret
    (stubs / "gh").write_text(GH_STUB)
    (stubs / "gh").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "GH_TOKEN" and not k.startswith("CLOUD_AGENT_")}
    env.update(PATH=f"{stubs}{os.pathsep}{os.environ['PATH']}", STUB_GH_LOGIN=login, KYBER_CLOUD="1" if cloud else "0",
               OS_TEST_UI_HOME=str(tmp_path / "home"))
    if gh_token:
        env["GH_TOKEN"] = "user-pat-value"  # pragma: allowlist secret
    args = [pwsh, "-NoProfile", "-File", str(CHECK), "-Synapse", str(tmp_path / "no-synapse"), "-Engine", "http://127.0.0.1:9"]
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=180)  # pragma: allowlist secret
    return result.stdout


def upload_line(out: str) -> str:
    [line] = [l for l in out.splitlines() if "gh upload" in l]
    return line


def test_the_cursor_github_app_warns_before_the_run_and_says_where_screenshots_go(tmp_path):
    line = upload_line(check(tmp_path, "", cloud=True, gh_token=False))  # pragma: allowlist secret
    assert line.startswith("WARN") and "not a user" in line and "can't attach screenshots" in line
    assert "GH_TOKEN" in line and str(tmp_path / "home" / "harness" / "runs") in line
    assert "kyber-media" in line and "GIF" in line


def test_a_cloud_vm_without_gh_token_warns_even_when_gh_reads(tmp_path):
    line = upload_line(check(tmp_path, "ben", cloud=True, gh_token=False))  # pragma: allowlist secret
    assert line.startswith("WARN") and "GH_TOKEN is not set" in line


def test_a_cursor_login_warns(tmp_path):
    line = upload_line(check(tmp_path, "cursor", cloud=True, gh_token=True))  # pragma: allowlist secret
    assert line.startswith("WARN") and "signed in as cursor" in line


def test_the_user_s_token_is_ok_and_never_printed(tmp_path):
    out = check(tmp_path, "ben", cloud=True, gh_token=True)  # pragma: allowlist secret
    assert upload_line(out).startswith("OK") and "signed in as ben" in upload_line(out)
    assert "user-pat-value" not in out


def test_a_personal_machine_with_a_user_login_needs_no_gh_token(tmp_path):
    assert upload_line(check(tmp_path, "ben", cloud=False, gh_token=False)).startswith("OK")  # pragma: allowlist secret
