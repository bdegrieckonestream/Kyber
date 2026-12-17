"""Tests for skills/xpf-cloud-pull/scripts/check_cloud_pull.ps1 and cloud_pull_secrets.ps1, against a fake
xperiflow checkout, a test environments map and a stub az, so no test needs Azure."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SKILL = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull"
CHECK = SKILL / "scripts" / "check_cloud_pull.ps1"
SECRETS = SKILL / "scripts" / "cloud_pull_secrets.ps1"
pwsh = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(pwsh is None, reason="needs pwsh")

SECRET = "s3cret-value-never-printed"  # pragma: allowlist secret
VALUES = {
    "CLOUD_SQL_SERVER": "sql-ds-aisqa2-ais2.database.windows.net",
    "CLOUD_FRAMEWORK_DATABASE_SCHEMA": "sqldb-ds-AIS2-framework",
    "CLOUD_DATASOURCES_DATABASE_SCHEMA": "sqldb-ds-AIS2-datasources",
    "CLOUD_SITE_NAME": "aisqa2.onestreamtest.com-AIS2",
    "CLOUD_STORAGE_ACCOUNT_NAME": "sgdsaisqa2ais2",
    "CLOUD_AZURE_RESOURCE_GROUP": "rg-ds-aisqa2-AIS2",
    "CLOUD_AZURE_SUBSCRIPTION_ID": "00000000-0000-0000-0000-000000000000",
}
FULL_CLOUD = dict(VALUES, CLOUD_SQL_USER="pull-user", CLOUD_SQL_PASSWORD=SECRET)
SECRET_NAMES = {"CLOUD_SQL_USER": "PRD1SQLUser", "CLOUD_SQL_PASSWORD": "PRD1SQLPassword"}
MAP = {
    "environments": {
        "aisqa2-ais2": {"kind": "qa", "vault": "kvaisqa2", "secrets": SECRET_NAMES, "values": VALUES},  # pragma: allowlist secret
        "xpfwtest": {"kind": "qa", "todo": "Ask Ben."},  # pragma: allowlist secret
        "prod-env": {"kind": "prod", "vault": "kvprod", "secrets": SECRET_NAMES, "values": VALUES},  # pragma: allowlist secret
        "half": {"kind": "qa", "vault": "kvx", "secrets": SECRET_NAMES, "values": dict(VALUES, CLOUD_AZURE_SUBSCRIPTION_ID=None), "todo": "Fill the subscription."},  # pragma: allowlist secret
    }
}

STUB_AZ = r"""#!/bin/sh
echo "$*" >> "$STUB_AZ_LOG"
case "$1 $2" in
  "account show") [ -n "$STUB_AZ_USER" ] && echo "$STUB_AZ_USER" && exit 0; exit 1 ;;
  "login --service-principal") exit 0 ;;
  "logout --username") exit 0 ;;
  "keyvault secret")
    case "$STUB_AZ_VAULT" in
      403) echo "ERROR: (Forbidden) Caller is not authorized to perform action on resource. Status: 403" >&2; exit 1 ;;
      missing) echo "ERROR: (SecretNotFound) A secret with (name/id) was not found" >&2; exit 1 ;;
    esac
    name=""; prev=""
    for a in "$@"; do [ "$prev" = "--name" ] && name="$a"; prev="$a"; done
    case "$*" in *"--query value"*) echo "value-of-$name-$STUB_AZ_SUFFIX" ;; *) echo "https://vault/secrets/$name" ;; esac
    exit 0 ;;
esac
exit 1
"""


def checkout(tmp_path: Path, cloud: dict[str, str] | None, env: str = "aisqa2-ais2") -> Path:
    repo = tmp_path / "xperiflow"
    (repo / "environment" / "cloud_sync").mkdir(parents=True)  # pragma: allowlist secret
    (repo / "xperiflow" / "config").mkdir(parents=True)  # pragma: allowlist secret
    (repo / "xperiflow" / "config" / "xperiflow_version_configuration.json").write_text(json.dumps({"framework_database_version": "5.0.0"}))
    (repo / ".env").write_text("FRAMEWORK_DATABASE_RESOURCE=MYPC\\SQLEXPRESS\n")
    if cloud is not None:
        (repo / f".env.cloud.{env}").write_text("".join(f"{k}={v}\n" for k, v in cloud.items()))
    return repo


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "environments.json"
    path.write_text(json.dumps(MAP))
    return path


@pytest.fixture
def az_env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "az").write_text(STUB_AZ)
    (bin_dir / "az").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CLOUD_"))}
    env.update(PATH=f"{bin_dir}{os.pathsep}{env['PATH']}", STUB_AZ_LOG=str(tmp_path / "az.log"), STUB_AZ_USER="dev@example.com", STUB_AZ_SUFFIX=SECRET)
    return env


def run(script: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    if env is None:
        env = {k: v for k, v in os.environ.items() if k not in FULL_CLOUD}
    return subprocess.run([pwsh, "-NoProfile", "-File", str(script), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env=env, timeout=90)


def check(repo: Path, map_file: Path, env_name: str = "aisqa2-ais2", offline: bool = True, env: dict[str, str] | None = None):  # pragma: allowlist secret
    return run(CHECK, "-Xperiflow", str(repo), "-SourceEnv", env_name, "-Map", str(map_file), *(["-Offline"] if offline else []), env=env)


def secrets(action: str, repo: Path, map_file: Path, env_name: str, env: dict[str, str]):
    return run(SECRETS, action, "-Xperiflow", str(repo), "-SourceEnv", env_name, "-Map", str(map_file), env=env)


def lines(result: subprocess.CompletedProcess, level: str, what: str) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith(level) and what in l]


# check_cloud_pull.ps1


def test_a_complete_env_file_passes_and_no_value_is_printed(tmp_path, map_file):
    result = check(checkout(tmp_path, FULL_CLOUD), map_file)
    assert lines(result, "OK", ".env.cloud.aisqa2-ais2") and lines(result, "OK", "environment")
    assert not lines(result, "FAIL", "CLOUD_")
    assert SECRET not in result.stdout and "SQLEXPRESS" not in result.stdout
    assert "XPF+How-to+Use+xpf-cloud-pull+skill" in result.stdout


def test_no_file_is_fine_when_the_map_can_write_it(tmp_path, map_file):
    result = check(checkout(tmp_path, None), map_file)
    assert lines(result, "OK", ".env.cloud.aisqa2-ais2") and "cloud_pull_secrets.ps1 write" in result.stdout
    assert not lines(result, "FAIL", ".env.cloud")


def test_missing_keys_point_at_the_writer_when_the_map_is_ready(tmp_path, map_file):
    cloud = dict(FULL_CLOUD, CLOUD_SQL_PASSWORD="<FROM KEY VAULT>")
    result = check(checkout(tmp_path, cloud), map_file)
    assert result.returncode == 1
    assert lines(result, "FAIL", "missing or placeholder: CLOUD_SQL_PASSWORD") and "vault kvaisqa2" in result.stdout


def test_an_environment_missing_from_the_map_is_asked_about(tmp_path, map_file):
    result = check(checkout(tmp_path, None, env="other"), map_file, env_name="other")
    assert lines(result, "ASK", "has no entry in environments.json")
    assert lines(result, "FAIL", "no entry to write it from") and "How to invoke" in result.stdout


def test_a_non_qa_environment_fails(tmp_path, map_file):
    result = check(checkout(tmp_path, FULL_CLOUD, env="prod-env"), map_file, env_name="prod-env")
    assert result.returncode == 1 and lines(result, "FAIL", "not marked kind: qa")  # pragma: allowlist secret


def test_an_unfinished_entry_says_what_is_missing(tmp_path, map_file):
    result = check(checkout(tmp_path, None, env="half"), map_file, env_name="half")
    assert lines(result, "WARN", "no value for: CLOUD_AZURE_SUBSCRIPTION_ID") and "Fill the subscription." in result.stdout
    assert "Cursor environment for half" in result.stdout
    assert lines(result, "FAIL", "can't write it")


def test_a_subscription_in_the_environment_finishes_a_null_map_entry(tmp_path, map_file, az_env):
    az_env["CLOUD_AZURE_SUBSCRIPTION_ID"] = VALUES["CLOUD_AZURE_SUBSCRIPTION_ID"]
    result = check(checkout(tmp_path, None, env="half"), map_file, env_name="half", env=az_env)
    assert lines(result, "OK", "environment") and "from this machine's environment: CLOUD_AZURE_SUBSCRIPTION_ID" in result.stdout
    assert "from vault kvx: CLOUD_SQL_USER, CLOUD_SQL_PASSWORD" in result.stdout
    assert not lines(result, "FAIL", ".env.cloud")


def test_the_check_skips_the_vault_for_a_login_set_in_the_environment(tmp_path, map_file, az_env):
    az_env.update(CLOUD_SQL_USER="pull-user", CLOUD_SQL_PASSWORD=SECRET)
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "environment") and not lines(result, "", "key vault")
    assert "keyvault" not in (tmp_path / "az.log").read_text() and SECRET not in result.stdout


def test_environment_variables_for_another_environment_fail(tmp_path, map_file, az_env):
    az_env["CLOUD_SQL_SERVER"] = "sql-ds-aistage-ais1.database.windows.net"
    result = check(checkout(tmp_path, None), map_file, env=az_env)
    assert result.returncode == 1 and lines(result, "FAIL", "environment") and "for another environment" in result.stdout


def test_site_name_case_and_storage_account_name(tmp_path, map_file):
    cloud = dict(FULL_CLOUD, CLOUD_SITE_NAME="aisqa2.onestreamtest.com-ais2", CLOUD_STORAGE_ACCOUNT_NAME="sgaisqa2ais1")
    result = check(checkout(tmp_path, cloud), map_file)
    assert lines(result, "FAIL", "CLOUD_SITE_NAME") and "case-sensitive" in result.stdout
    assert lines(result, "WARN", "is not sgdsaisqa2ais2")


def test_no_cloud_sync_stops_early(tmp_path, map_file):
    result = check(tmp_path, map_file)
    assert result.returncode == 1 and lines(result, "FAIL", "xperiflow checkout")


def test_read_access_needs_no_admin(tmp_path, map_file, az_env):
    result = check(checkout(tmp_path, FULL_CLOUD), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "key vault kvaisqa2") and "already has read access to PRD1SQLPassword" in result.stdout
    assert "no admin action needed" in result.stdout and SECRET not in result.stdout


def test_a_403_names_the_role_and_the_vault(tmp_path, map_file, az_env):
    az_env["STUB_AZ_VAULT"] = "403"
    result = check(checkout(tmp_path, FULL_CLOUD), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert result.returncode == 1
    assert lines(result, "FAIL", "key vault kvaisqa2")
    assert "ask an admin for the Key Vault Secrets User role on kvaisqa2 for dev@example.com" in result.stdout


# cloud_pull_secrets.ps1


def test_write_reads_the_vault_writes_the_file_and_remove_deletes_it(tmp_path, map_file, az_env):
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert SECRET not in result.stdout and "value-of" not in result.stdout
    written = (repo / ".env.cloud.aisqa2-ais2").read_text()
    assert written.startswith("# Written by Kyber")
    assert f"CLOUD_SQL_PASSWORD=value-of-PRD1SQLPassword-{SECRET}" in written
    assert "CLOUD_SITE_NAME=aisqa2.onestreamtest.com-AIS2" in written
    assert "--name PRD1SQLUser" in (tmp_path / "az.log").read_text()
    assert secrets("remove", repo, map_file, "aisqa2-ais2", az_env).returncode == 0
    assert not (repo / ".env.cloud.aisqa2-ais2").exists()


def test_write_signs_in_the_service_principal_and_remove_signs_it_out(tmp_path, map_file, az_env):
    az_env.update(AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET=SECRET, AZURE_TENANT_ID="tenant", STUB_AZ_USER="")
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "service principal sp-id" in result.stdout and SECRET not in result.stdout
    secrets("remove", repo, map_file, "aisqa2-ais2", az_env)
    log = (tmp_path / "az.log").read_text()
    assert "login --service-principal --username sp-id" in log and "logout --username sp-id" in log


def test_write_on_a_403_names_the_role_and_writes_nothing(tmp_path, map_file, az_env):
    az_env["STUB_AZ_VAULT"] = "403"
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1
    assert "Key Vault Secrets User role on kvaisqa2 for dev@example.com" in result.stdout
    assert not (repo / ".env.cloud.aisqa2-ais2").exists()


def test_write_on_a_missing_secret(tmp_path, map_file, az_env):
    az_env["STUB_AZ_VAULT"] = "missing"
    result = secrets("write", checkout(tmp_path, None), map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1 and "kvaisqa2 has no secret PRD1SQLUser" in result.stdout


@pytest.mark.parametrize(
    "env_name,message",
    [("other", "has no entry in"), ("prod-env", "Kyber pulls only from QA environments"), ("xpfwtest", "has no value for CLOUD_SQL_SERVER"), ("half", "has no value for CLOUD_AZURE_SUBSCRIPTION_ID")],
)
def test_write_refuses_environments_it_cannot_serve(tmp_path, map_file, az_env, env_name, message):
    result = secrets("write", checkout(tmp_path, None, env=env_name), map_file, env_name, az_env)
    assert result.returncode == 1 and message in result.stdout
    assert not (tmp_path / "az.log").exists()


def test_write_takes_the_subscription_from_the_environment_and_the_login_from_the_vault(tmp_path, map_file, az_env):
    az_env["CLOUD_AZURE_SUBSCRIPTION_ID"] = "11111111-2222-3333-4444-555555555555"
    repo = checkout(tmp_path, None, env="half")
    result = secrets("write", repo, map_file, "half", az_env)
    assert result.returncode == 0, result.stdout
    assert "from the environment: CLOUD_AZURE_SUBSCRIPTION_ID" in result.stdout and "from the vault: CLOUD_SQL_USER, CLOUD_SQL_PASSWORD" in result.stdout
    assert "11111111" not in result.stdout and SECRET not in result.stdout
    written = (repo / ".env.cloud.half").read_text()
    assert "CLOUD_AZURE_SUBSCRIPTION_ID=11111111-2222-3333-4444-555555555555" in written
    assert f"CLOUD_SQL_USER=value-of-PRD1SQLUser-{SECRET}" in written


def test_write_uses_every_key_set_in_the_environment_and_never_signs_in(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, CLOUD_SITE_NAME="override.onestreamtest.com-AIS2", AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET="x", AZURE_TENANT_ID="t")  # pragma: allowlist secret
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "from the vault: none" in result.stdout and SECRET not in result.stdout
    written = (repo / ".env.cloud.aisqa2-ais2").read_text()
    assert f"CLOUD_SQL_PASSWORD={SECRET}" in written and "CLOUD_SITE_NAME=override.onestreamtest.com-AIS2" in written
    assert not (tmp_path / "az.log").exists()
    assert secrets("remove", repo, map_file, "aisqa2-ais2", az_env).returncode == 0 and not (tmp_path / "az.log").exists()


def test_write_refuses_environment_variables_for_another_environment(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, CLOUD_SQL_SERVER="sql-ds-aistage-ais1.database.windows.net")
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1 and "for another environment" in result.stdout
    assert not (repo / ".env.cloud.aisqa2-ais2").exists()


def test_a_file_kyber_did_not_write_is_never_overwritten_or_removed(tmp_path, map_file, az_env):
    repo = checkout(tmp_path, FULL_CLOUD)
    assert secrets("write", repo, map_file, "aisqa2-ais2", az_env).returncode == 1
    secrets("remove", repo, map_file, "aisqa2-ais2", az_env)
    assert (repo / ".env.cloud.aisqa2-ais2").read_text().startswith("CLOUD_SQL_SERVER=")


def test_the_shipped_map_has_aisqa2_on_kvaisqa2_and_marks_the_rest():
    shipped = json.loads((SKILL / "environments.json").read_text())["environments"]
    assert shipped["aisqa2-ais2"]["vault"] == "kvaisqa2"
    assert shipped["aisqa2-ais2"]["secrets"] == SECRET_NAMES
    assert shipped["aisqa2-ais2"]["kind"] == "qa"  # pragma: allowlist secret
    aistage = shipped["aistage-ais1"]
    assert aistage["kind"] == "qa" and aistage["vault"] == "kv-cs-aistage-ais1"
    assert aistage["secrets"] == {"CLOUD_SQL_USER": "XPERIFLOW-SQL-USER", "CLOUD_SQL_PASSWORD": "XPERIFLOW-SQL-PASSWORD"}
    assert aistage["values"]["CLOUD_STORAGE_ACCOUNT_NAME"] == "sgds" + "aistage-ais1".replace("-", "")
    assert set(aistage["unverified"]) <= set(aistage["values"])
    for name, entry in shipped.items():
        assert entry.get("todo"), name
    for name in ("aisqa2-ais2", "aistage-ais1"):
        assert shipped[name]["values"]["CLOUD_AZURE_SUBSCRIPTION_ID"] is None, "the subscription ID is never committed"
        assert "Cursor environment" in shipped[name]["todo"]
