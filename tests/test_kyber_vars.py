"""Tests for skills/kyber/scripts/kyber_vars.py, which merges a run's prompt variables over the environment, and for
the fix-bug playbook's ticket-only defaults."""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_vars.py"
FIX_BUG = REPO_ROOT / "skills" / "kyber" / "playbooks" / "fix-bug" / "PLAYBOOK.md"
spec = importlib.util.spec_from_file_location("kyber_vars", SCRIPT)
kv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kv)

SECRET = "s3cr3t-value-never-printed"  # pragma: allowlist secret
PROMPT = (
    "Do this ticket https://example.atlassian.net/browse/AIE-123?FILTER_ID=9 "
    f"SITE_NAME=ais-me-cloud.onestreamtest.com-AIS1, AZURE_CLIENT_SECRET=\"{SECRET} with space\" "
    "and `XPF_PACKAGE_PAT=abc'd` PATH=/evil LD_PRELOAD=/x.so where x=1 and N=2."
)


def run(tmp_path: Path, prompt: str, *args: str, environ: dict[str, str] | None = None, capsys=None) -> tuple[int, str]:
    task = tmp_path / "prompt.txt"
    task.write_text(prompt, encoding="utf-8")
    code = kv.main(["--task-file", str(task), "--out", str(tmp_path / "run.env"), *args], environ=environ or {})
    return code, capsys.readouterr().out if capsys else ""


def test_prompt_values_are_parsed_quoted_and_trimmed():
    values, ignored = kv.parse_prompt(PROMPT)
    assert values == {
        "SITE_NAME": "ais-me-cloud.onestreamtest.com-AIS1",
        "AZURE_CLIENT_SECRET": f"{SECRET} with space",
        "XPF_PACKAGE_PAT": "abc'd",
    }
    assert ignored == ["LD_PRELOAD"]


def test_a_url_query_and_prose_are_not_variables():
    values, _ = kv.parse_prompt("see https://x.test/a?SITE_NAME=q&OTHER_ONE=r and x=1, A=2, $HOME_DIR=3")
    assert values == {}


def test_the_last_value_in_the_prompt_wins():
    values, _ = kv.parse_prompt("SITE_NAME=first then SITE_NAME='second one'")
    assert values == {"SITE_NAME": "second one"}


def test_the_prompt_overrides_the_environment_and_names_report_their_source(tmp_path, capsys):
    environ = {"SITE_NAME": "injected", "AZURE_CLIENT_ID": "id", "AZURE_TENANT_ID": ""}
    code, out = run(
        tmp_path, PROMPT, "--name", "SITE_NAME", "--name", "AZURE_CLIENT_ID", "--name", "AZURE_TENANT_ID",
        environ=environ, capsys=capsys,
    )
    assert code == 0
    lines = out.splitlines()
    assert "SITE_NAME: prompt (overrides the environment)" in lines
    assert "AZURE_CLIENT_SECRET: prompt" in lines
    assert "AZURE_CLIENT_ID: environment" in lines
    assert "AZURE_TENANT_ID: not set" in lines
    assert "LD_PRELOAD: ignored (reserved; set it in the environment instead)" in lines
    assert not any(line.startswith("PATH") for line in lines)
    assert lines[-1].startswith("wrote ") and "(3 from the prompt)" in lines[-1]
    assert SECRET not in out and "injected" not in out and "ais-me-cloud" not in out


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
def test_the_env_file_is_private_and_holds_only_prompt_values(tmp_path, capsys):
    run(tmp_path, PROMPT, environ={"AZURE_CLIENT_ID": "from-env"}, capsys=capsys)
    env_file = tmp_path / "run.env"
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    text = env_file.read_text(encoding="utf-8")
    assert "from-env" not in text and "PATH=" not in text and "LD_PRELOAD" not in text


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_sourcing_the_sh_file_sets_the_prompt_values_over_the_environment(tmp_path, capsys):
    run(tmp_path, PROMPT, capsys=capsys)
    script = f'. "{tmp_path / "run.env"}"; printf "%s|%s|%s" "$SITE_NAME" "$AZURE_CLIENT_SECRET" "$XPF_PACKAGE_PAT"'
    result = subprocess.run(
        ["bash", "-c", script], env={**os.environ, "SITE_NAME": "injected"}, capture_output=True, text=True, check=True  # pragma: allowlist secret
    )
    assert result.stdout == f"ais-me-cloud.onestreamtest.com-AIS1|{SECRET} with space|abc'd"


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="needs pwsh")
def test_dot_sourcing_the_ps1_file_sets_the_prompt_values(tmp_path, capsys):
    task = tmp_path / "prompt.txt"
    task.write_text(PROMPT, encoding="utf-8")
    assert kv.main(["--task-file", str(task), "--out", str(tmp_path / "run.ps1"), "--format", "ps1"], environ={}) == 0
    script = f". '{tmp_path / 'run.ps1'}'; Write-Output \"$env:AZURE_CLIENT_SECRET|$env:XPF_PACKAGE_PAT\""
    result = subprocess.run(["pwsh", "-NoProfile", "-Command", script], capture_output=True, text=True, check=True)  # pragma: allowlist secret
    assert result.stdout.strip() == f"{SECRET} with space|abc'd"


def test_ps1_output_must_end_in_ps1(tmp_path, capsys):
    code, _ = run(tmp_path, PROMPT, "--format", "ps1")
    assert code == 2
    assert "needs an --out ending in .ps1" in capsys.readouterr().err
    assert not (tmp_path / "run.env").exists()


def test_no_prompt_variables_still_writes_a_loadable_file(tmp_path, capsys):
    code, out = run(tmp_path, "Do this ticket AIE-1", "--name", "SITE_NAME", capsys=capsys)
    assert code == 0
    assert (tmp_path / "run.env").read_text(encoding="utf-8") == ""
    assert out.splitlines()[0] == "SITE_NAME: not set"


def test_an_unreadable_prompt_fails_with_exit_2(tmp_path, capsys):
    code = kv.main(["--task-file", str(tmp_path / "missing.txt"), "--out", str(tmp_path / "run.env")], environ={})
    assert code == 2
    assert "FAIL can't read the prompt" in capsys.readouterr().err
    assert not (tmp_path / "run.env").exists()


def test_the_cli_reads_the_prompt_from_stdin(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--task-file", "-", "--out", str(tmp_path / "run.env")],
        input=f"AZURE_CLIENT_SECRET={SECRET}", capture_output=True, text=True, check=True,  # pragma: allowlist secret
        env={k: v for k, v in os.environ.items() if k != "AZURE_CLIENT_SECRET"},
    )
    assert result.stdout.splitlines()[0] == "AZURE_CLIENT_SECRET: prompt"
    assert SECRET not in result.stdout + result.stderr


PRODUCT = re.compile(r"onestream|synapse|xperiflow|os-test-ui|os-bug-repro|xpf-cloud-pull|jira|\bben\b", re.I)


def test_fix_bug_stays_generic():
    assert PRODUCT.findall(FIX_BUG.read_text(encoding="utf-8")) == []


def test_fix_bug_runs_its_defaults_from_a_ticket_link_alone():
    text = FIX_BUG.read_text(encoding="utf-8")
    assert "Do this ticket <URL>" in text
    assert "kyber_vars.py" in text
    assert "No fix is written until this step has gone red" in text
    assert "A regression test is the default" in text
    for heading in ("**PR**", "**Screenshots**", "**Tests**", "**Skipped**"):
        assert heading in text
