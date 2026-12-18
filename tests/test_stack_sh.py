"""Tests for skills/os-test-ui/scripts/stack.sh up: the environment next dev starts with on a Linux cloud VM. tmux, curl
and npx are stubs, so no Synapse, Node or network is needed."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

STACK = Path(__file__).parent.parent / "skills" / "os-test-ui" / "scripts" / "stack.sh"
bash = shutil.which("bash")

pytestmark = pytest.mark.skipif(bash is None or os.name == "nt", reason="needs a POSIX bash")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def vm(tmp_path: Path) -> dict:
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "tmux").write_text("#!/bin/sh\nexit 0\n")
    (stubs / "curl").write_text("#!/bin/sh\nprintf 200\n")
    node24 = tmp_path / "home" / ".nvm" / "versions" / "node" / "v24.11.0" / "bin"
    node24.mkdir(parents=True)  # pragma: allowlist secret
    (node24 / "node").write_text("#!/bin/sh\n")
    seen = tmp_path / "next-dev-env"
    (node24 / "npx").write_text(
        f'#!/bin/sh\necho "AUTH_SECRET=$AUTH_SECRET STORAGE=${{AZURE_STORAGE_CONNECTION_STRING-unset}}'
        f'${{AZURE_STORAGE_ACCOUNT_NAME-unset}}${{AZURE_STORAGE_CONTAINER-unset}} NODE=$(command -v node)" > "{seen}"\n'
    )
    for f in (*stubs.iterdir(), node24 / "node", node24 / "npx"):
        f.chmod(0o755)
    wt = tmp_path / "wt"
    (wt / "node_modules").mkdir(parents=True)  # pragma: allowlist secret
    (wt / "dev-fixtures").mkdir()
    (wt / "dev-fixtures" / "application-backend-mapping.json").write_text(json.dumps({"mappings": {}}))
    env = dict(
        os.environ, HOME=str(tmp_path / "home"), PATH=f"{stubs}{os.pathsep}{os.environ['PATH']}",
        AZURE_STORAGE_CONNECTION_STRING="injected", AZURE_STORAGE_ACCOUNT_NAME="injected", AZURE_STORAGE_CONTAINER="injected",
    )
    return {"env": env, "wt": wt, "run": tmp_path / "run", "seen": seen, "node24": node24}


def up(vm: dict) -> subprocess.CompletedProcess:
    args = [bash, str(STACK), "up", "pr", str(vm["wt"]), str(free_port()), str(vm["run"])]
    return subprocess.run(args, env=vm["env"], capture_output=True, text=True, timeout=60)  # pragma: allowlist secret


def auth_secret(vm: dict) -> str:
    return re.search(r"^AUTH_SECRET=(.*)$", (vm["wt"] / ".env.local").read_text(), re.M).group(1)


def test_up_writes_a_local_auth_secret_and_next_dev_starts_with_it_without_the_injected_storage(vm):
    result = up(vm)
    assert result.returncode == 0, result.stdout + result.stderr
    secret = auth_secret(vm)
    assert len(secret) >= 32 and secret not in result.stdout + result.stderr
    launcher = vm["run"] / "stack" / "pr.run.sh"
    assert secret not in launcher.read_text()
    subprocess.run([bash, str(launcher)], env=vm["env"], capture_output=True, text=True, timeout=60, check=True)  # pragma: allowlist secret
    seen = vm["seen"].read_text()
    assert f"AUTH_SECRET={secret} " in seen
    assert "STORAGE=unsetunsetunset" in seen
    assert f"NODE={vm['node24'] / 'node'}" in seen


def test_a_second_up_keeps_the_worktree_s_auth_secret(vm):
    assert up(vm).returncode == 0
    first = auth_secret(vm)
    (vm["run"] / "stack" / "pr.port").unlink()
    assert up(vm).returncode == 0
    assert auth_secret(vm) == first
