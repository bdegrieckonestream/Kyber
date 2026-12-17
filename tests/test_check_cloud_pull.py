"""Tests for skills/xpf-cloud-pull/scripts/check_cloud_pull.ps1 in -Offline mode, against a fake xperiflow checkout."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull" / "scripts" / "check_cloud_pull.ps1"
pwsh = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(pwsh is None, reason="needs pwsh")

SECRET = "s3cret-value-never-printed"  # pragma: allowlist secret
FULL_CLOUD = {
    "CLOUD_SQL_SERVER": "sql-ds-aisqa2-ais2.database.windows.net",
    "CLOUD_FRAMEWORK_DATABASE_SCHEMA": "sqldb-ds-AIS2-framework",
    "CLOUD_DATASOURCES_DATABASE_SCHEMA": "sqldb-ds-AIS2-datasources",
    "CLOUD_SITE_NAME": "aisqa2.onestreamtest.com-AIS2",
    "CLOUD_SQL_USER": "pull-user",
    "CLOUD_SQL_PASSWORD": SECRET,
    "CLOUD_STORAGE_ACCOUNT_NAME": "sgdsaisqa2ais2",
    "CLOUD_AZURE_RESOURCE_GROUP": "rg-ds-aisqa2-AIS2",
    "CLOUD_AZURE_SUBSCRIPTION_ID": "00000000-0000-0000-0000-000000000000",
}


def checkout(tmp_path: Path, cloud: dict[str, str] | None, env: str = "aisqa2-ais2") -> Path:
    repo = tmp_path / "xperiflow"
    (repo / "environment" / "cloud_sync").mkdir(parents=True)  # pragma: allowlist secret
    (repo / "xperiflow" / "config").mkdir(parents=True)  # pragma: allowlist secret
    (repo / "xperiflow" / "config" / "xperiflow_version_configuration.json").write_text(json.dumps({"framework_database_version": "5.0.0"}))
    (repo / ".env").write_text("FRAMEWORK_DATABASE_RESOURCE=MYPC\\SQLEXPRESS\n")
    if cloud is not None:
        (repo / f".env.cloud.{env}").write_text("".join(f"{k}={v}\n" for k, v in cloud.items()))
    return repo


def run(repo: Path, env: str = "aisqa2-ais2") -> subprocess.CompletedProcess:
    return subprocess.run(
        [pwsh, "-NoProfile", "-File", str(SCRIPT), "-Xperiflow", str(repo), "-SourceEnv", env, "-Offline"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        timeout=60,
    )


def lines(result: subprocess.CompletedProcess, level: str, what: str) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith(level) and what in l]


def test_a_complete_env_file_passes_and_no_value_is_printed(tmp_path):
    result = run(checkout(tmp_path, FULL_CLOUD))
    assert lines(result, "OK", ".env.cloud.aisqa2-ais2")
    assert not lines(result, "FAIL", "CLOUD_")
    assert not lines(result, "WARN", "CLOUD_STORAGE_ACCOUNT_NAME")
    assert SECRET not in result.stdout and "SQLEXPRESS" not in result.stdout
    assert "XPF+How-to+Use+xpf-cloud-pull+skill" in result.stdout


def test_missing_keys_and_key_vault_placeholders_get_their_fix(tmp_path):
    cloud = dict(FULL_CLOUD, CLOUD_SQL_PASSWORD="<FROM KEY VAULT>")
    del cloud["CLOUD_AZURE_RESOURCE_GROUP"]
    result = run(checkout(tmp_path, cloud))
    assert result.returncode == 1
    assert lines(result, "FAIL", "missing or placeholder: CLOUD_AZURE_RESOURCE_GROUP")
    assert lines(result, "FAIL", "missing CLOUD_SQL_PASSWORD: copy from key vault kvaisqa2")


def test_credentials_outside_aisqa2_are_asked_for(tmp_path):
    cloud = dict(FULL_CLOUD, CLOUD_SQL_USER="", CLOUD_STORAGE_ACCOUNT_NAME="sgdsxpfwtest")
    result = run(checkout(tmp_path, cloud, env="xpfwtest"), env="xpfwtest")
    assert lines(result, "ASK", "missing CLOUD_SQL_USER")
    assert not lines(result, "FAIL", "kvaisqa2")


def test_site_name_case_and_storage_account_name(tmp_path):
    cloud = dict(FULL_CLOUD, CLOUD_SITE_NAME="aisqa2.onestreamtest.com-ais2", CLOUD_STORAGE_ACCOUNT_NAME="sgaisqa2ais1")
    result = run(checkout(tmp_path, cloud))
    assert lines(result, "FAIL", "CLOUD_SITE_NAME") and "case-sensitive" in result.stdout
    assert lines(result, "WARN", "is not sgdsaisqa2ais2")


def test_a_missing_env_cloud_file_points_at_the_template(tmp_path):
    result = run(checkout(tmp_path, None))
    assert result.returncode == 1
    assert lines(result, "FAIL", "missing at") and "How to invoke" in result.stdout and "kvaisqa2" in result.stdout


def test_no_cloud_sync_stops_early(tmp_path):
    result = run(tmp_path)
    assert result.returncode == 1
    assert lines(result, "FAIL", "xperiflow checkout")
    assert "How-to: https://" in result.stdout


def test_every_run_asks_about_the_firewall_free_checks_and_local_data(tmp_path):
    result = run(checkout(tmp_path, FULL_CLOUD))
    assert lines(result, "SKIP", "azure, network, sql")
    assert lines(result, "ASK", "projects") and lines(result, "ASK", "local data")
