"""Tests for skills/xpf-cloud-pull/scripts/check_cloud_pull.ps1, cloud_pull_secrets.ps1 and CloudPullDiscovery.psm1,
against a fake xperiflow checkout, a test environments map, a stub az (tests/fixtures/az_stub.py) and a stub DNS
(STUB_DNS), so no test needs Azure or the network."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull"
CHECK = SKILL / "scripts" / "check_cloud_pull.ps1"
SECRETS = SKILL / "scripts" / "cloud_pull_secrets.ps1"
STUB = Path(__file__).parent / "fixtures" / "az_stub.py"
pwsh = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(pwsh is None, reason="needs pwsh")

SECRET = "s3cret-value-never-printed"  # pragma: allowlist secret
SUB = "00000000-0000-0000-0000-000000000000"
FULL_CLOUD = {
    "CLOUD_SQL_SERVER": "sql-ds-aisqa2-ais2.database.windows.net",
    "CLOUD_FRAMEWORK_DATABASE_SCHEMA": "sqldb-ds-AIS2-framework",
    "CLOUD_DATASOURCES_DATABASE_SCHEMA": "sqldb-ds-AIS2-datasources",
    "CLOUD_SITE_NAME": "aisqa2.onestreamtest.com-AIS2",
    "CLOUD_STORAGE_ACCOUNT_NAME": "sgdsaisqa2ais2",
    "CLOUD_AZURE_RESOURCE_GROUP": "rg-ds-aisqa2-AIS2",
    "CLOUD_AZURE_SUBSCRIPTION_ID": SUB,
    "CLOUD_SQL_USER": "pull-user",
    "CLOUD_SQL_PASSWORD": SECRET,
}
SECRET_NAMES = {"CLOUD_SQL_USER": "PRD1SQLUser", "CLOUD_SQL_PASSWORD": "PRD1SQLPassword"}
MAP = {
    "environments": {
        "aisqa2-ais2": {"kind": "qa", "vault": "kvaisqa2", "secrets": SECRET_NAMES},  # pragma: allowlist secret
        "xpfwtest": {"kind": "qa", "todo": "Ask Ben."},  # pragma: allowlist secret
        "prodenv-ais1": {"kind": "prod"},  # pragma: allowlist secret
        "stulab26-ais1": {"kind": "unknown"},  # pragma: allowlist secret
    }
}

# Every host these tests reach, and whether it resolves (public / privatelink) or is NXDOMAIN (absent).
DNS = {
    "sql-ds-aisqa2-ais2.database.windows.net": "public",
    "aisqa2.onestreamtest.com": "public",
    "sgdsaisqa2ais2.blob.core.windows.net": "public",
    "sql-ds-qops1-ais1.database.windows.net": "public",
    "qops1.onestreamtest.com": "public",
    "sgdsqops1ais1.blob.core.windows.net": "public",
}


def graph_rows(env: str = "aisqa2", inst: str = "ais2", site: str | None = "aisqa2.onestreamtest.com-AIS2", storage: str | None = None) -> list[dict]:
    rg = f"rg-ds-{env}-{inst.upper()}"
    base = f"/subscriptions/{SUB}/resourceGroups/{rg}/providers"
    server = f"sql-ds-{env}-{inst}"
    account = storage or f"sgds{env}{inst}"
    rows = [
        {"id": f"{base}/Microsoft.Sql/servers/{server}", "name": server, "type": "microsoft.sql/servers", "resourceGroup": rg.lower(), "subscriptionId": SUB, "tags": {}, "fqdn": f"{server}.database.windows.net"},
        {"id": f"{base}/Microsoft.Sql/servers/{server}/databases/sqldb-ds-{inst.upper()}-framework", "name": f"sqldb-ds-{inst.upper()}-framework", "type": "microsoft.sql/servers/databases", "subscriptionId": SUB, "tags": {}},
        {"id": f"{base}/Microsoft.Storage/storageAccounts/{account}", "name": account, "type": "microsoft.storage/storageaccounts", "subscriptionId": SUB, "tags": {}},
    ]
    if site:
        tags = {"SiteName": site, "ais_storage_account": account}
        rows.append({"id": f"{base}/Microsoft.Compute/virtualMachineScaleSets/vmss-caller", "name": "vmss-caller", "type": "microsoft.compute/virtualmachinescalesets", "subscriptionId": SUB, "tags": tags})
    return rows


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
    (bin_dir / "az").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{STUB}" "$@"\n')
    (bin_dir / "az").chmod(0o755)
    (bin_dir / "az.cmd").write_text(f'@"{sys.executable}" "{STUB}" %*\r\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CLOUD_"))}
    env.update(
        PATH=f"{bin_dir}{os.pathsep}{env['PATH']}",
        STUB_AZ_LOG=str(tmp_path / "az.log"),
        STUB_AZ_USER="dev@example.com",
        STUB_AZ_SUFFIX=SECRET,
        STUB_AZ_SUBS=SUB,
        STUB_DNS=json.dumps(DNS),
        STUB_EGRESS_IP="3.41.220.95",
        STUB_CURSOR_IPS="offline",
    )
    return env


def with_graph(tmp_path: Path, env: dict[str, str], rows: list[dict], vaults: dict[str, str]) -> dict[str, str]:
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(rows))
    env.update(STUB_AZ_GRAPH=str(path), STUB_AZ_VAULTS=json.dumps(vaults))
    return env


def dns(env: dict[str, str], **changes: str) -> dict[str, str]:
    m = dict(DNS)
    m.update(changes)
    env["STUB_DNS"] = json.dumps(m)
    return env


def run(script: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    if env is None:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CLOUD_"))}
    return subprocess.run([pwsh, "-NoProfile", "-File", str(script), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env=env, timeout=120)


def check(repo: Path, map_file: Path, env_name: str = "aisqa2-ais2", offline: bool = True, env: dict[str, str] | None = None, extra: list[str] | None = None):  # pragma: allowlist secret
    args = ["-Xperiflow", str(repo), "-SourceEnv", env_name, "-Map", str(map_file), *(["-Offline"] if offline else []), *(extra or [])]
    return run(CHECK, *args, env=env)


def secrets(action: str, repo: Path, map_file: Path, env_name: str, env: dict[str, str], extra: list[str] | None = None):
    return run(SECRETS, action, "-Xperiflow", str(repo), "-SourceEnv", env_name, "-Map", str(map_file), *(extra or []), env=env)


def lines(result: subprocess.CompletedProcess, level: str, what: str) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith(level) and what in l]


def az_log(tmp_path: Path) -> str:
    log = tmp_path / "az.log"
    return log.read_text() if log.exists() else ""


# QA gate — refused before any call


@pytest.mark.parametrize(
    "env_name,message",
    [
        ("prodenv-ais1", "marked kind: prod"),
        ("stulab26-ais1", "marked kind: unknown"),
        ("aisqa2-prd1", "prd instance"),
        ("custprod-ais1", "looks like a production or customer environment"),
        ("notanenv", "is not an <env>-ais<N> name"),
    ],
)
def test_the_qa_gate_refuses_before_any_azure_call(tmp_path, map_file, az_env, env_name, message):
    result = secrets("write", checkout(tmp_path, None, env=env_name), map_file, env_name, az_env)
    assert result.returncode == 1 and message in result.stdout
    assert not (tmp_path / "az.log").exists()


# Admin-free discovery (no management-plane role)


def test_write_resolves_every_non_secret_value_admin_free_from_conventions(tmp_path, map_file, az_env):
    # No graph rows (no Reader), DNS resolves, the SQL login comes from the vault.
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "by naming convention: CLOUD_SQL_SERVER" in result.stdout
    assert "the principal's only subscription: CLOUD_AZURE_SUBSCRIPTION_ID" in result.stdout
    assert not lines(result, "FAIL", "")
    written = (repo / ".env.cloud.aisqa2-ais2").read_text()
    for line in (
        "CLOUD_SQL_SERVER=sql-ds-aisqa2-ais2.database.windows.net",
        "CLOUD_FRAMEWORK_DATABASE_SCHEMA=sqldb-ds-AIS2-framework",
        "CLOUD_DATASOURCES_DATABASE_SCHEMA=sqldb-ds-AIS2-datasources",
        "CLOUD_SITE_NAME=aisqa2.onestreamtest.com-AIS2",
        "CLOUD_STORAGE_ACCOUNT_NAME=sgdsaisqa2ais2",
        "CLOUD_AZURE_RESOURCE_GROUP=rg-ds-aisqa2-AIS2",
        f"CLOUD_AZURE_SUBSCRIPTION_ID={SUB}",
    ):
        assert line in written
    assert SECRET not in result.stdout and "value-of" not in result.stdout and SUB not in result.stdout


def test_an_unmapped_environment_is_confirmed_qa_by_onestreamtest_dns(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kv-cs-qops1-ais1": "ok"})
    repo = checkout(tmp_path, None, env="qops1-ais1")
    result = secrets("write", repo, map_file, "qops1-ais1", az_env)
    assert result.returncode == 0, result.stdout
    written = (repo / ".env.cloud.qops1-ais1").read_text()
    assert "CLOUD_SQL_SERVER=sql-ds-qops1-ais1.database.windows.net" in written
    assert f"CLOUD_SQL_USER=value-of-XPERIFLOW-SQL-USER-{SECRET}" in written
    assert SECRET not in result.stdout


def test_an_undeployed_environment_fails_on_dns(tmp_path, map_file, az_env):
    dns(az_env)  # resets to DNS without any "notreal" host
    result = secrets("write", checkout(tmp_path, None, env="notreal9-ais1"), map_file, "notreal9-ais1", az_env)
    assert result.returncode == 1 and lines(result, "FAIL", "discovery") and "not a deployed environment" in result.stdout


def test_a_mapped_env_with_no_public_dns_warns_but_still_resolves(tmp_path, map_file, az_env):
    # aisqa2 is QA per the map; private networking (no public DNS) must not hard-fail it.
    az_env["STUB_DNS"] = json.dumps({})
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert lines(result, "WARN", "discovery") and "may be on a private network" in result.stdout
    assert "CLOUD_SQL_SERVER=sql-ds-aisqa2-ais2.database.windows.net" in (repo / ".env.cloud.aisqa2-ais2").read_text()


def test_a_private_endpoint_warns_without_claiming_public_access_is_off(tmp_path, map_file, az_env):
    dns(az_env, **{"sql-ds-qops1-ais1.database.windows.net": "privatelink", "sgdsqops1ais1.blob.core.windows.net": "privatelink"})
    with_graph(tmp_path, az_env, [], {"kv-cs-qops1-ais1": "ok"})
    result = secrets("write", checkout(tmp_path, None, env="qops1-ais1"), map_file, "qops1-ais1", az_env)
    assert result.returncode == 0, result.stdout
    sql = lines(result, "WARN", "cloud sql")
    assert sql and "private endpoint" in sql[0] and "40615" in sql[0] and "47073" in sql[0] and "public access may be off" not in sql[0]
    assert lines(result, "WARN", "cloud storage") and "--copy-via-caller-vm" in result.stdout


def test_a_private_endpoint_on_a_resource_open_to_cloud_agents_is_ok(tmp_path, map_file, az_env):
    dns(az_env, **{"sql-ds-aisqa2-ais2.database.windows.net": "privatelink", "sgdsaisqa2ais2.blob.core.windows.net": "privatelink"})
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert not lines(result, "WARN", "cloud sql") and not lines(result, "WARN", "cloud storage")
    assert lines(result, "OK", "cloud sql") and "sql-ds-aisqa2-ais2" in result.stdout and "cursor-egress.json" in result.stdout
    assert lines(result, "OK", "cloud storage")


# Resource Graph as an optional upgrade


def test_resource_graph_overrides_a_renamed_storage_account(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, graph_rows(storage="renamedacct"), {"kvaisqa2": "ok"})
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "from VM tags in Azure" in result.stdout or "confirmed in Azure" in result.stdout
    assert "CLOUD_STORAGE_ACCOUNT_NAME=renamedacct" in (repo / ".env.cloud.aisqa2-ais2").read_text()


def test_a_customer_domain_site_tag_is_refused(tmp_path, map_file, az_env):
    dns(az_env, **{"sql-ds-acme1-ais1.database.windows.net": "public", "acme1.onestreamtest.com": "public", "sgdsacme1ais1.blob.core.windows.net": "public"})
    with_graph(tmp_path, az_env, graph_rows("acme1", "ais1", "acme1.onestreamcloud.com-AIS1"), {"kv-cs-acme1-ais1": "ok"})
    repo = checkout(tmp_path, None, env="acme1-ais1")
    result = secrets("write", repo, map_file, "acme1-ais1", az_env)
    assert result.returncode == 1 and "not an internal onestreamtest.com site" in result.stdout
    assert not (repo / ".env.cloud.acme1-ais1").exists()


# The SQL login


def test_a_403_names_the_admin_free_fix_and_the_role(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "policy", "kv-cs-aisqa2-ais2": "rbac"})
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1
    [line] = lines(result, "FAIL", "key vault kvaisqa2")
    assert "set CLOUD_SQL_USER and CLOUD_SQL_PASSWORD as one Cursor secret pair" in line
    assert "az login --use-device-code, then run with -HumanLogin" in line
    assert "az keyvault set-policy --name kvaisqa2 --object-id 11111111-2222-3333-4444-555555555555 --secret-permissions get" in line
    assert not (repo / ".env.cloud.aisqa2-ais2").exists()


def test_human_login_uses_the_existing_az_login_not_the_service_principal(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env.update(AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET=SECRET, AZURE_TENANT_ID="t", STUB_AZ_USER="ben@example.com")
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env, extra=["-HumanLogin"])
    assert result.returncode == 0, result.stdout
    assert "login --service-principal" not in az_log(tmp_path)


def test_write_falls_back_to_the_next_vault_when_the_hinted_one_is_gone(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "novault", "kv-cs-aisqa2-ais2": "ok"})
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert f"CLOUD_SQL_USER=value-of-XPERIFLOW-SQL-USER-{SECRET}" in (repo / ".env.cloud.aisqa2-ais2").read_text()


def test_write_signs_in_the_service_principal_and_remove_signs_it_out(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env.update(AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET=SECRET, AZURE_TENANT_ID="tenant", STUB_AZ_USER="")
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "service principal sp-id" in result.stdout and SECRET not in result.stdout
    secrets("remove", repo, map_file, "aisqa2-ais2", az_env)
    log = az_log(tmp_path)
    assert "login --service-principal --username sp-id" in log and "logout --username sp-id" in log


def test_a_stale_service_principal_secret_names_the_team_secret_and_is_not_retried(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env.update(AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET=SECRET, AZURE_TENANT_ID="tenant", STUB_AZ_USER="",
                  STUB_AZ_LOGIN="ERROR: AADSTS7000215: Invalid client secret provided. Trace ID: x")
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1, result.stdout
    assert "AZURE_CLIENT_SECRET is stale" in result.stdout and "AADSTS7000215 (invalid client secret)" in result.stdout
    assert "Update the team AZURE_CLIENT_SECRET" in result.stdout and SECRET not in result.stdout
    assert az_log(tmp_path).count("login --service-principal") == 1
    assert not (repo / ".env.cloud.aisqa2-ais2").exists()


# Precedence and the another-environment guard


def test_the_environment_and_the_map_override_discovery(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env["CLOUD_SITE_NAME"] = "override.onestreamtest.com-AIS2"
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert "from this machine's environment: CLOUD_SITE_NAME" in result.stdout
    assert "CLOUD_SITE_NAME=override.onestreamtest.com-AIS2" in (repo / ".env.cloud.aisqa2-ais2").read_text()


def test_write_uses_every_key_set_in_the_environment_and_never_signs_in(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET="x", AZURE_TENANT_ID="t")  # pragma: allowlist secret
    repo = checkout(tmp_path, None)
    result = secrets("write", repo, map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert SECRET not in result.stdout and "from this machine's environment" in result.stdout
    assert f"CLOUD_SQL_PASSWORD={SECRET}" in (repo / ".env.cloud.aisqa2-ais2").read_text()
    assert not (tmp_path / "az.log").exists()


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


# check_cloud_pull.ps1


def test_a_complete_env_file_passes_and_no_value_is_printed(tmp_path, map_file):
    result = check(checkout(tmp_path, FULL_CLOUD), map_file)
    assert lines(result, "OK", ".env.cloud.aisqa2-ais2")
    assert not lines(result, "FAIL", "CLOUD_")
    assert SECRET not in result.stdout and "SQLEXPRESS" not in result.stdout
    assert "XPF+How-to+Use+xpf-cloud-pull+skill" in result.stdout


def test_offline_names_the_work_left(tmp_path, map_file):
    result = check(checkout(tmp_path, None), map_file)
    assert lines(result, "WARN", "environment") and "to discover in Azure" in result.stdout
    assert lines(result, "SKIP", ".env.cloud.aisqa2-ais2")


def test_the_preflight_discovers_admin_free_and_checks_vault_access(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "key vault kvaisqa2") and "already has read access" in result.stdout
    assert lines(result, "OK", "environment") and "by naming convention" in result.stdout
    assert lines(result, "OK", ".env.cloud.aisqa2-ais2")
    assert SECRET not in result.stdout and "--query value" not in az_log(tmp_path)


def test_the_preflight_warns_when_management_rights_are_missing_for_the_pull_steps(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env["STUB_AZ_GROUP"] = "denied"
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "WARN", "resource group") and "block public IPs" in result.stdout
    assert lines(result, "WARN", "storage access") and "--copy-via-caller-vm" in result.stdout
    assert not lines(result, "FAIL", "resource group")


def test_the_check_skips_azure_when_the_environment_supplies_everything(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD)
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "environment") and not lines(result, "", "key vault")
    log = az_log(tmp_path)
    assert "SQLUser" not in log and "SQL-USER" not in log and "rest --method" not in log and SECRET not in result.stdout


def test_environment_variables_for_another_environment_fail(tmp_path, map_file, az_env):
    az_env["CLOUD_SQL_SERVER"] = "sql-ds-aistage-ais1.database.windows.net"
    result = check(checkout(tmp_path, None), map_file, env=az_env)
    assert result.returncode == 1 and lines(result, "FAIL", "environment") and "for another environment" in result.stdout


def test_site_name_case_and_storage_account_name(tmp_path, map_file):
    cloud = dict(FULL_CLOUD, CLOUD_SITE_NAME="aisqa2.onestreamtest.com-ais2", CLOUD_STORAGE_ACCOUNT_NAME="sgaisqa2ais1")
    result = check(checkout(tmp_path, cloud), map_file)
    assert lines(result, "FAIL", "CLOUD_SITE_NAME") and "case-sensitive" in result.stdout
    assert lines(result, "WARN", "is not sgdsaisqa2ais2")


def test_windows_sqlpackage_is_looked_for_where_the_pull_looks(tmp_path, map_file):
    repo = checkout(tmp_path, FULL_CLOUD)
    (repo / "bin").mkdir()
    (repo / "bin" / "sqlpackage.exe").write_text("not where the pull looks")
    result = check(repo, map_file, extra=["-Platform", "windows"])
    assert lines(result, "FAIL", "sqlpackage") and "none in environment/cloud_sync/bin" in result.stdout

    tool = repo / "environment" / "cloud_sync" / "bin" / "sqlpackage" / "sqlpackage.exe"
    tool.parent.mkdir(parents=True)  # pragma: allowlist secret
    tool.write_text("no version resource")
    result = check(repo, map_file, extra=["-Platform", "windows"])
    assert not lines(result, "FAIL", "sqlpackage") and lines(result, "WARN", "sqlpackage") and "no readable file version" in result.stdout


def test_no_cloud_sync_stops_early(tmp_path, map_file):
    result = check(tmp_path, map_file)
    assert result.returncode == 1 and lines(result, "FAIL", "xperiflow checkout")


def test_the_shipped_map_holds_hints_only():
    shipped = json.loads((SKILL / "environments.json").read_text())["environments"]
    assert shipped["aisqa2-ais2"]["vault"] == "kvaisqa2" and shipped["aisqa2-ais2"]["secrets"] == SECRET_NAMES
    aistage = shipped["aistage-ais1"]
    assert aistage["vault"] == "kvaisqa2"
    assert aistage["secrets"] == {"CLOUD_SQL_USER": "AISTAGE-AIS1-SQL-USER", "CLOUD_SQL_PASSWORD": "AISTAGE-AIS1-SQL-PASSWORD"}
    assert shipped["stulab26-ais1"]["kind"] != "qa"  # pragma: allowlist secret
    for name, entry in shipped.items():
        assert entry.get("kind"), name
        assert "CLOUD_AZURE_SUBSCRIPTION_ID" not in entry.get("values", {}), "the subscription ID is never committed"


# Cursor egress and the network allowlist (CursorEgress.psm1)

EGRESS = SKILL / "cursor-egress.json"
BLOCKS = {"anyrun-aws-use1-prod-tg7r": ["3.41.220.64/26"], "anyrun-aws-use1-prod-96n7": ["3.41.214.64/26"], "anyrun-aws-use2-prod-xx3j": ["3.43.77.64/26"], "anyrun-aws-usw2-prod-69uc": ["3.42.159.192/26"]}


def ips_json(**extra: list[str]) -> str:
    return json.dumps({"version": 1, "cloudAgents": {**BLOCKS, "us5": ["3.13.103.163/32"], **extra}})


def test_the_shipped_allowlist_is_the_four_anyrun_blocks():
    doc = json.loads(EGRESS.read_text())
    assert doc["allowlisted"] == {k: v[0] for k, v in BLOCKS.items()}
    assert doc["source"] == "https://cursor.com/docs/ips.json"


@pytest.mark.parametrize("ip", ["3.41.220.95", "3.41.214.90", "3.43.77.70", "3.42.159.255"])
def test_an_egress_ip_in_any_anyrun_block_is_allowlisted(tmp_path, map_file, az_env, ip):
    az_env.update(FULL_CLOUD, STUB_EGRESS_IP=ip, STUB_CURSOR_IPS=ips_json())
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    [line] = lines(result, "OK", "  egress  ")
    assert ip in line and "allowlisted" in line


def test_an_egress_ip_outside_the_blocks_is_flagged_with_the_fix(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, STUB_EGRESS_IP="3.41.220.95,3.13.103.163", STUB_CURSOR_IPS=ips_json())
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "3.41.220.95 is in 3.41.220.64/26")
    [line] = lines(result, "WARN", "  egress  ")
    assert "3.13.103.163 is outside the allowlisted Cursor blocks" in line and "legacy cluster us5" in line
    assert "40615" in line and "AuthorizationFailure" in line and "ForbiddenByFirewall" not in line


def test_an_egress_ip_with_no_live_list_is_still_flagged(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, STUB_EGRESS_IP="3.41.221.10")
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    [line] = lines(result, "WARN", "  egress  ")
    assert "outside the allowlisted" in line and "ForbiddenByFirewall" in line


def test_a_non_cursor_ip_is_not_flagged(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, STUB_EGRESS_IP="203.0.113.7", STUB_CURSOR_IPS=ips_json())
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "  egress  ") and "not a Cursor cloud-agent address" in result.stdout and not lines(result, "WARN", "  egress  ")


def test_rotated_published_blocks_warn(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, STUB_CURSOR_IPS=ips_json(**{"anyrun-aws-euw1-prod-new1": ["3.50.0.64/26"]}))
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "WARN", "cursor ranges") and "anyrun-aws-euw1-prod-new1=3.50.0.64/26" in result.stdout


# Storage access: the error code names the fix


@pytest.mark.parametrize(
    "mode, expected",
    [
        ("mismatch", ["AuthorizationPermissionMismatch", "Storage Blob Data Reader", "Owner or User Access Administrator"]),
        ("network", ["AuthorizationFailure", "network rules", "egress line"]),
    ],
)
def test_the_storage_probe_names_the_missing_data_role_or_the_network_rule(tmp_path, map_file, az_env, mode, expected):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env["STUB_AZ_STORAGE"] = mode
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    [line] = lines(result, "WARN", "storage access")
    assert all(e in line for e in expected), line


def test_a_working_oauth_login_reads_storage(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env["STUB_AZ_STORAGE"] = "ok"
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "storage access") and "OAuth fallback works" in result.stdout


def test_a_vault_firewall_403_names_the_network_fix(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "firewall", "kv-cs-aisqa2-ais2": "novault"})
    result = secrets("write", checkout(tmp_path, None), map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 1
    [line] = lines(result, "FAIL", "key vault kvaisqa2")
    assert "ForbiddenByFirewall" in line and "egress" in line and "Cursor secret pair" in line


def test_a_vault_rbac_403_names_the_role_and_who_can_grant_it(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "novault", "kv-cs-aisqa2-ais2": "rbac"})
    result = secrets("write", checkout(tmp_path, None), map_file, "aisqa2-ais2", az_env)
    [line] = lines(result, "FAIL", "key vault kv-cs-aisqa2-ais2")
    assert "ForbiddenByRbac" in line and "Key Vault Secrets User" in line and "Owner or User Access Administrator" in line


# The per-environment storage SAS (CLOUD_STORAGE_SAS_<ENV>)

SAS = "sv=2024-11-04&ss=b&srt=sco&sp=rl&se=2099-01-01T00:00:00Z&sig=c2VjcmV0LXNpZ25hdHVyZQ%3D%3D"  # pragma: allowlist secret
SAS_VAR = "CLOUD_STORAGE_SAS_AISQA2_AIS2"


def test_a_good_account_sas_is_probed_and_never_printed(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env.update({SAS_VAR: SAS, "STUB_BLOB_PROBE": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "storage sas") and "lists sgdsaisqa2ais2's containers" in result.stdout
    assert "c2VjcmV0" not in result.stdout and "sig=" not in result.stdout
    assert "storage container list" not in az_log(tmp_path)


@pytest.mark.parametrize(
    "sas, message",
    [
        ("sv=2024&sp=rl", "is not a SAS token"),
        ("sv=2024&sp=r&sig=x", "lacks read and list"),
        ("sv=2024&sp=rl&se=2020-01-01T00:00:00Z&sig=x", "expired"),
    ],
)
def test_a_bad_sas_fails_offline_without_printing_it(tmp_path, map_file, sas, message):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CLOUD_"))}
    env[SAS_VAR] = sas
    result = check(checkout(tmp_path, FULL_CLOUD), map_file, env=env)
    [line] = lines(result, "FAIL", "storage sas")
    assert message in line and "sig=x" not in result.stdout


def test_a_rejected_sas_names_the_fix(tmp_path, map_file, az_env):
    az_env.update(FULL_CLOUD, **{SAS_VAR: SAS, "STUB_BLOB_PROBE": "AuthenticationFailed"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    [line] = lines(result, "FAIL", "storage sas")
    assert "AuthenticationFailed" in line and "new read/list SAS" in line


# cloud_storage_copy.ps1

COPY = SKILL / "scripts" / "cloud_storage_copy.ps1"
AZCOPY_STUB = """import json, os, sys
with open(os.environ["STUB_AZCOPY_LOG"], "a") as log:
    log.write(json.dumps({"args": sys.argv[1:], "login": os.environ.get("AZCOPY_AUTO_LOGIN_TYPE", "")}) + "\\n")
print("INFO: copying " + sys.argv[2])
if os.environ.get("STUB_AZCOPY_FAIL"):
    print("RESPONSE ERROR (ServiceCode=" + os.environ["STUB_AZCOPY_FAIL"] + ")")
    sys.exit(1)
"""


@pytest.fixture
def azcopy_env(tmp_path: Path, az_env: dict[str, str]) -> dict[str, str]:
    stub = tmp_path / "azcopy_stub.py"
    stub.write_text(AZCOPY_STUB)
    (tmp_path / "bin" / "azcopy").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{stub}" "$@"\n')
    (tmp_path / "bin" / "azcopy").chmod(0o755)
    az_env.update(STUB_AZCOPY_LOG=str(tmp_path / "azcopy.log"))
    az_env.pop("AZCOPY_AUTO_LOGIN_TYPE", None)
    return az_env


def copy(map_file: Path, env: dict[str, str], env_name: str = "aisqa2-ais2", *containers: str):
    return run(COPY, "-SourceEnv", env_name, "-Container", ",".join(containers or ("site-name-hash-abc-data",)), "-Destination", "/tmp/blobs", "-Map", str(map_file), env=env)


def azcopy_calls(tmp_path: Path) -> list[dict]:
    return [json.loads(l) for l in (tmp_path / "azcopy.log").read_text().splitlines()]


def test_copy_uses_the_sas_when_set_and_never_prints_it(tmp_path, map_file, azcopy_env):
    azcopy_env[SAS_VAR] = SAS
    result = copy(map_file, azcopy_env)
    assert result.returncode == 0, result.stdout
    [call] = azcopy_calls(tmp_path)
    assert call["args"][1] == f"https://sgdsaisqa2ais2.blob.core.windows.net/site-name-hash-abc-data?{SAS}"
    assert call["login"] == "" and f"SAS from {SAS_VAR}" in result.stdout
    assert "c2VjcmV0" not in result.stdout and "<SAS not shown>" in result.stdout


def test_copy_takes_a_comma_list_through_pwsh_file(tmp_path, map_file, azcopy_env):
    azcopy_env[SAS_VAR] = SAS
    result = copy(map_file, azcopy_env, "aisqa2-ais2", "site-name-hash-abc-one", "site-name-hash-abc-two")
    assert result.returncode == 0, result.stdout
    assert [c["args"][1].split("?")[0].rsplit("/", 1)[1] for c in azcopy_calls(tmp_path)] == ["site-name-hash-abc-one", "site-name-hash-abc-two"]


def test_copy_falls_back_to_the_az_login_without_a_sas(tmp_path, map_file, azcopy_env):
    result = copy(map_file, azcopy_env)
    assert result.returncode == 0, result.stdout
    [call] = azcopy_calls(tmp_path)
    assert call["args"][1] == "https://sgdsaisqa2ais2.blob.core.windows.net/site-name-hash-abc-data" and call["login"] == "AZCLI"


def test_copy_failure_names_the_storage_fix(tmp_path, map_file, azcopy_env):
    azcopy_env["STUB_AZCOPY_FAIL"] = "AuthorizationPermissionMismatch"
    result = copy(map_file, azcopy_env)
    assert result.returncode == 1
    [line] = lines(result, "FAIL", "copy")
    assert "Storage Blob Data Reader" in line and "CLOUD_STORAGE_SAS_<ENV>" in line


def test_copy_keeps_the_qa_gate_and_rejects_bad_container_names(tmp_path, map_file, azcopy_env):
    assert "marked kind: prod" in copy(map_file, azcopy_env, "prodenv-ais1").stdout
    bad = copy(map_file, azcopy_env, "aisqa2-ais2", "../etc")
    assert bad.returncode == 1 and "is not a container name" in bad.stdout
    assert not (tmp_path / "azcopy.log").exists()


# The SAS from kvaisqa2 (CLOUD-STORAGE-SAS-<ENV>), after the variable and before OAuth


def test_the_preflight_finds_the_vault_sas_by_id_only(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    az_env["STUB_AZ_SAS"] = SAS
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "OK", "storage sas") and "kvaisqa2/CLOUD-STORAGE-SAS-AISQA2-AIS2 exists" in result.stdout
    log = az_log(tmp_path)
    assert "--name CLOUD-STORAGE-SAS-AISQA2-AIS2 --query id" in log and "CLOUD-STORAGE-SAS-AISQA2-AIS2 --query value" not in log
    assert "storage container list" not in log and "c2VjcmV0" not in result.stdout


def test_the_preflight_warns_and_falls_back_to_oauth_without_a_vault_sas(tmp_path, map_file, az_env):
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)  # pragma: allowlist secret
    assert lines(result, "WARN", "storage sas") and "no secret CLOUD-STORAGE-SAS-AISQA2-AIS2 in kvaisqa2" in result.stdout
    assert "storage container list" in az_log(tmp_path)


def test_the_variable_wins_over_the_vault(tmp_path, map_file, azcopy_env):
    with_graph(tmp_path, azcopy_env, [], {"kvaisqa2": "ok"})
    azcopy_env.update({SAS_VAR: SAS, "STUB_AZ_SAS": "sv=1&sp=rl&sig=fromvault"})
    result = copy(map_file, azcopy_env)
    assert result.returncode == 0, result.stdout
    assert azcopy_calls(tmp_path)[0]["args"][1].endswith(SAS) and "keyvault" not in az_log(tmp_path)


def test_copy_reads_the_vault_sas_when_no_variable_and_never_prints_it(tmp_path, map_file, azcopy_env):
    with_graph(tmp_path, azcopy_env, [], {"kvaisqa2": "ok"})
    azcopy_env["STUB_AZ_SAS"] = SAS
    result = copy(map_file, azcopy_env, "aistage-ais1")
    assert result.returncode == 0, result.stdout
    [call] = azcopy_calls(tmp_path)
    assert call["args"][1] == f"https://sgdsaistageais1.blob.core.windows.net/site-name-hash-abc-data?{SAS}" and call["login"] == ""
    assert "--vault-name kvaisqa2 --name CLOUD-STORAGE-SAS-AISTAGE-AIS1 --query value" in az_log(tmp_path)
    assert "SAS from kvaisqa2/CLOUD-STORAGE-SAS-AISTAGE-AIS1" in result.stdout and "c2VjcmV0" not in result.stdout


def test_copy_falls_back_to_oauth_when_the_vault_denies(tmp_path, map_file, azcopy_env):
    with_graph(tmp_path, azcopy_env, [], {"kvaisqa2": "firewall"})
    result = copy(map_file, azcopy_env)
    assert result.returncode == 0, result.stdout
    assert lines(result, "WARN", "storage sas") and "ForbiddenByFirewall" in result.stdout
    assert azcopy_calls(tmp_path)[0]["login"] == "AZCLI"


# cloud_pull.ps1: the pull with --skip-container-copy plus the SAS copy, or the pull alone without a SAS

PULL = SKILL / "scripts" / "cloud_pull.ps1"
LOCAL_KEY = "bG9jYWwta2V5LW5ldmVyLXByaW50ZWQ="  # pragma: allowlist secret
LOCAL_SITE = "MYPC-local"
CLOUD_SITE = "aistage.onestreamtest.com-AIS1"
STUB_PULL = """import json, os, sys
with open(os.environ["STUB_PULL_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
with open(os.environ["STUB_PULL_LOG"] + ".target", "w") as target:
    target.write(os.environ.get("FRAMEWORK_DATABASE_RESOURCE", ""))
print("==> [teardown] Done")
sys.exit(int(os.environ.get("STUB_PULL_EXIT", "0")))
"""
STUB_CONFIG = """import os
from types import SimpleNamespace
def load_sync_config(source_env, repo_root):
    assert (repo_root / f".env.cloud.{source_env}").exists()
    local = SimpleNamespace(framework_database_resource="MYPC", datasources_database_resource="MYPC", framework_database_schema="Xperiflow", sql_user="u", sql_password="p", site_name=os.environ["STUB_LOCAL_SITE"])
    if os.environ.get("STUB_CONFIG_FAIL"):
        raise RuntimeError(os.environ["STUB_CONFIG_FAIL"])
    local.datasources_database_schema = "XperiflowDataSources"
    cloud = SimpleNamespace(site_name=os.environ["STUB_CLOUD_SITE"], framework_database_schema="sqldb-ds-AIS1-framework", datasources_database_schema="sqldb-ds-AIS1-datasources", sql_server="sql-ds-aistage-ais1.database.windows.net", sql_user="cu", sql_password="cloud-pw-never-shown")
    return SimpleNamespace(local=local, cloud=cloud)
"""
STUB_STORAGE = """import hashlib, json, os
def compute_site_hash(site_name, length=16):
    return hashlib.sha256(site_name.encode()).hexdigest()[:length]
def discover_systeminfo_containers(*, server, db, user, password):
    return [tuple(r) for r in json.loads(os.environ["STUB_SYSTEMINFO"]).get(db, [])]
"""


def site_hash(site: str, length: int = 16) -> str:
    import hashlib

    return hashlib.sha256(site.encode()).hexdigest()[:length]


def container(site: str, suffix: str, length: int = 16) -> str:
    return f"site-name-hash-{site_hash(site, length)}-{suffix}"


def pull_checkout(tmp_path: Path) -> Path:
    repo = checkout(tmp_path, {"CLOUD_SQL_SERVER": "sql-ds-aistage-ais1.database.windows.net"}, env="aistage-ais1")
    sync = repo / "environment" / "cloud_sync"
    (sync / "pull_from_cloud.py").write_text(STUB_PULL)
    (sync / "config.py").write_text(STUB_CONFIG)
    (sync / "storage_copy.py").write_text(STUB_STORAGE)
    (repo / ".env").write_text(f"FRAMEWORK_DATABASE_RESOURCE=MYPC\nAZURE_STORAGE_ACCOUNT_NAME=sglocaldev\nAZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=https;AccountName=sglocaldev;AccountKey={LOCAL_KEY};EndpointSuffix=core.windows.net\n")
    return repo


@pytest.fixture
def pull_env(tmp_path: Path, azcopy_env: dict[str, str]) -> dict[str, str]:
    rows = {
        "Xperiflow": [["FrameworkSiteConfigContext", container(LOCAL_SITE, "framework")]],
        "FOR_12": [["ProjectSiteConfigContext", container(LOCAL_SITE, "project", 8)], ["Other", container(LOCAL_SITE, "framework")]],
    }
    azcopy_env.update(STUB_PULL_LOG=str(tmp_path / "pull.log"), STUB_LOCAL_SITE=LOCAL_SITE, STUB_CLOUD_SITE=CLOUD_SITE, STUB_SYSTEMINFO=json.dumps(rows))
    return azcopy_env


def cloud_pull(repo: Path, map_file: Path, env: dict[str, str], *extra: str, platform: str = "windows"):  # pragma: allowlist secret
    return run(PULL, "-Xperiflow", str(repo), "-SourceEnv", "aistage-ais1", "-ProjectIds", "12", "-Python", sys.executable, "-Map", str(map_file), "-Platform", platform, *extra, env=env)


def pull_calls(tmp_path: Path) -> list[list[str]]:
    path = tmp_path / "pull.log"
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


SAS_STAGE = "CLOUD_STORAGE_SAS_AISTAGE_AIS1"
FEED_TOKENS = ("UV_PUBLISH_TOKEN", "AZURE_DEV_OPS_PAT", "XPF_PACKAGE_PAT")


def test_with_a_sas_the_pull_skips_storage_and_kyber_copies_into_the_local_containers(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = SAS
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 0, result.stdout
    [args] = pull_calls(tmp_path)
    assert args[:4] == ["--source-env", "aistage-ais1", "--project-ids", "12"]
    assert args[-1] == "--skip-container-copy"
    calls = azcopy_calls(tmp_path)
    assert [(c["args"][1].split("?")[0], c["args"][2].split("?")[0]) for c in calls] == [
        (f"https://sgdsaistageais1.blob.core.windows.net/{container(CLOUD_SITE, 'framework')}", f"https://sglocaldev.blob.core.windows.net/{container(LOCAL_SITE, 'framework')}"),
        (f"https://sgdsaistageais1.blob.core.windows.net/{container(CLOUD_SITE, 'project', 8)}", f"https://sglocaldev.blob.core.windows.net/{container(LOCAL_SITE, 'project', 8)}"),
    ]
    assert all(c["args"][1].endswith(SAS) and "sig=ZHN0" in c["args"][2] for c in calls)
    assert f"storage container create --name {container(LOCAL_SITE, 'framework')}" in az_log(tmp_path)
    for secret in ("c2VjcmV0", LOCAL_KEY, "ZHN0LXNpZw"):
        assert secret not in result.stdout


def test_without_a_sas_the_pull_runs_unchanged_and_copies_storage_itself(tmp_path, map_file, pull_env):
    with_graph(tmp_path, pull_env, [], {"kvaisqa2": "ok"})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env, "--skip-datasources")
    assert result.returncode == 0, result.stdout
    [args] = pull_calls(tmp_path)
    assert "--skip-container-copy" not in args and args[-1] == "--skip-datasources"
    assert "the pull copies storage itself" in result.stdout and not (tmp_path / "azcopy.log").exists()


def test_the_vault_sas_is_checked_by_id_and_read_only_by_the_copy(tmp_path, map_file, pull_env):
    with_graph(tmp_path, pull_env, [], {"kvaisqa2": "ok"})
    pull_env["STUB_AZ_SAS"] = SAS
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 0, result.stdout
    assert pull_calls(tmp_path)[0][-1] == "--skip-container-copy"
    log = az_log(tmp_path)
    assert log.index("CLOUD-STORAGE-SAS-AISTAGE-AIS1 --query id") < log.index("CLOUD-STORAGE-SAS-AISTAGE-AIS1 --query value")
    assert len(azcopy_calls(tmp_path)) == 2 and "c2VjcmV0" not in result.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX conda layout and shell stubs")
def test_without_python_the_pull_runs_with_the_pyxperiflow_conda_env(tmp_path, map_file, pull_env):
    with_graph(tmp_path, pull_env, [], {"kvaisqa2": "ok"})
    env_python = tmp_path / "conda" / "envs" / "pyxperiflow" / "bin" / "python"
    env_python.parent.mkdir(parents=True)  # pragma: allowlist secret
    env_python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    env_python.chmod(0o755)
    conda = tmp_path / "bin" / "conda"
    conda.write_text(f"#!/bin/sh\necho '{json.dumps({'envs': [str(tmp_path / 'conda'), str(env_python.parent.parent)]})}'\n")
    conda.chmod(0o755)
    env = {k: v for k, v in pull_env.items() if not k.startswith("CONDA_")}
    result = run(PULL, "-Xperiflow", str(pull_checkout(tmp_path)), "-SourceEnv", "aistage-ais1", "-ProjectIds", "12", "-Map", str(map_file), "-Platform", "windows", env=env)
    assert result.returncode == 0, result.stdout
    assert lines(result, "OK", "python") and str(env_python) in result.stdout and len(pull_calls(tmp_path)) == 1


def test_a_failed_pull_copies_nothing(tmp_path, map_file, pull_env):
    pull_env.update({SAS_STAGE: SAS, "STUB_PULL_EXIT": "3"})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 1 and lines(result, "FAIL", "pull")
    assert not (tmp_path / "azcopy.log").exists()


@pytest.mark.parametrize("flag", ["--copy-via-caller-vm", "--skip-container-copy"])
def test_the_pull_s_own_storage_flags_pass_through_and_kyber_copies_nothing(tmp_path, map_file, pull_env, flag):
    pull_env[SAS_STAGE] = SAS
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env, flag)
    assert result.returncode == 0, result.stdout
    [args] = pull_calls(tmp_path)
    assert args.count("--skip-container-copy") == (1 if flag == "--skip-container-copy" else 0) and flag in args
    assert not (tmp_path / "azcopy.log").exists()


def test_a_dry_run_copies_nothing(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = SAS
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env, "--dry-run")
    assert result.returncode == 0, result.stdout
    assert pull_calls(tmp_path)[0][-2:] == ["--dry-run", "--skip-container-copy"] and not (tmp_path / "azcopy.log").exists()


def test_a_resume_maps_rows_still_on_the_cloud_hash_and_warns_on_unknown_ones(tmp_path, map_file, pull_env):
    pull_env.update({SAS_STAGE: SAS, "STUB_SYSTEMINFO": json.dumps({"Xperiflow": [["A", container(CLOUD_SITE, "framework")], ["B", "site-name-hash-0000000000000000-x"]]})})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env, "--skip-import")
    assert result.returncode == 0, result.stdout
    [call] = azcopy_calls(tmp_path)
    assert call["args"][2].startswith(f"https://sglocaldev.blob.core.windows.net/{container(LOCAL_SITE, 'framework')}?")
    assert "site-name-hash-0000000000000000-x carries neither site's hash" in result.stdout


def test_a_failed_copy_says_to_rerun_with_skip_import(tmp_path, map_file, pull_env):
    pull_env.update({SAS_STAGE: SAS, "STUB_AZCOPY_FAIL": "AuthorizationFailure"})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 1 and "network rules block" in result.stdout and "--skip-import" in result.stdout


def test_a_bad_sas_stops_before_the_pull(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = "sv=2024&sp=r&sig=abc"  # pragma: allowlist secret
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 1 and "lacks read and list" in result.stdout and not pull_calls(tmp_path)


@pytest.fixture
def sqlpackage(tmp_path: Path, pull_env: dict[str, str]) -> Path:
    tool = tmp_path / "tools" / "sqlpackage"
    tool.parent.mkdir()
    tool.write_text("#!/bin/sh\necho 170.4.83.3\n")
    tool.chmod(0o755)
    pull_env["HOME"] = str(tmp_path / "home")
    return tool


def linux_pull(repo: Path, map_file: Path, env: dict[str, str], tool: Path | None, *extra: str, bootstrap: bool = False):  # pragma: allowlist secret
    env = {k: v for k, v in env.items() if k.upper() != "OS"}
    return cloud_pull(repo, map_file, env, *(["-SqlPackage", str(tool)] if tool else []), *([] if bootstrap else ["-NoBootstrap"]), *extra, platform="linux")


@pytest.mark.skipif(sys.platform == "win32", reason="the bootstrap is Linux only")
def test_linux_without_a_feed_token_names_the_team_secrets_and_pulls_nothing(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    env = {k: v for k, v in pull_env.items() if k not in ("SITE_NAME", *FEED_TOKENS)}
    repo = pull_checkout(tmp_path)
    result = linux_pull(repo, map_file, env, sqlpackage, bootstrap=True)  # pragma: allowlist secret
    assert result.returncode == 1, result.stdout
    [fail] = lines(result, "FAIL", "secrets")
    assert all(name in fail for name in FEED_TOKENS) and "SITE_NAME" not in fail
    assert "team or environment secret" in fail and "Teams get no personal secrets" in fail
    assert not pull_calls(tmp_path) and not (repo / "container.env").exists()


def test_linux_plans_the_kyber_import_then_pulls_with_skip_import(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = pull_checkout(tmp_path)
    result = linux_pull(repo, map_file, pull_env, sqlpackage, "--dry-run", "--skip-datasources")
    assert result.returncode == 0, result.stdout
    plans = [l for l in result.stdout.splitlines() if l.startswith("OK    plan")]
    assert [p.split("acquire ")[1].split(".bacpac")[0] for p in plans] == ["sqldb-ds-AIS1-framework", "FOR_12"]
    [args] = pull_calls(tmp_path)
    assert args[-4:] == ["--dry-run", "--skip-datasources", "--skip-container-copy", "--skip-import"]
    link = repo / "environment" / "cloud_sync" / "bin" / "sqlpackage.exe"
    assert link.is_symlink() and link.resolve() == sqlpackage.resolve()


def test_linux_points_the_projects_at_the_docker_engine_s_sql_server(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = pull_checkout(tmp_path)
    (repo / "container.env").write_text("FRAMEWORK_DATABASE_RESOURCE='sql-server,1433'\n")
    result = linux_pull(repo, map_file, pull_env, sqlpackage, "--dry-run")
    assert result.returncode == 0, result.stdout
    assert "would point projects [12] at sql-server,1433, the SQL server in container.env" in result.stdout
    assert result.stdout.index("OK    pull") < result.stdout.index("engine pointers")


def test_linux_without_the_docker_stack_keeps_the_env_file_s_sql_server(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, sqlpackage, "--skip-import")
    assert result.returncode == 0, result.stdout
    assert "no container.env; the projects keep .env's SQL server" in result.stdout


def test_windows_leaves_the_project_pointers_to_the_pull(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = SAS
    repo = pull_checkout(tmp_path)
    (repo / "container.env").write_text("FRAMEWORK_DATABASE_RESOURCE=sql-server,1433\n")
    result = cloud_pull(repo, map_file, pull_env, "--skip-import")
    assert result.returncode == 0, result.stdout
    assert "engine pointers" not in result.stdout


def test_linux_keeps_a_sqlpackage_the_checkout_already_has(tmp_path, map_file, pull_env, sqlpackage):
    repo = pull_checkout(tmp_path)
    own = repo / "environment" / "cloud_sync" / "bin" / "x" / "sqlpackage.exe"
    own.parent.mkdir(parents=True)
    own.write_text("mine")
    result = linux_pull(repo, map_file, pull_env, sqlpackage, "--dry-run")
    assert result.returncode == 0, result.stdout
    assert not (repo / "environment" / "cloud_sync" / "bin" / "sqlpackage.exe").exists() and own.read_text() == "mine"


def test_linux_with_skip_import_imports_nothing(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, sqlpackage, "--skip-import")
    assert result.returncode == 0, result.stdout
    [args] = pull_calls(tmp_path)
    assert args.count("--skip-import") == 1 and "OK    plan" not in result.stdout and "OK    import" not in result.stdout


def test_linux_without_sqlpackage_stops_before_the_pull(tmp_path, map_file, pull_env, sqlpackage):
    pull_env["PATH"] = os.pathsep.join(p for p in pull_env["PATH"].split(os.pathsep) if not any((Path(p) / name).exists() for name in ("sqlpackage", "sqlpackage.exe")))
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, None)
    assert result.returncode == 1 and lines(result, "FAIL", "sqlpackage") and "aka.ms/sqlpackage-linux" in result.stdout
    assert not pull_calls(tmp_path)


def test_a_failed_linux_import_runs_no_pull(tmp_path, map_file, pull_env, sqlpackage):
    pull_env.update({SAS_STAGE: SAS, "STUB_CONFIG_FAIL": "bad config"})
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, sqlpackage)
    assert result.returncode == 1 and lines(result, "FAIL", "import") and "bacpacs already in" in result.stdout
    assert not pull_calls(tmp_path) and not (tmp_path / "azcopy.log").exists()


def test_an_emulator_destination_is_staged_on_disk(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = SAS
    repo = pull_checkout(tmp_path)
    (repo / ".env").write_text(
        f"FRAMEWORK_DATABASE_RESOURCE=MYPC\nAZURE_STORAGE_ACCOUNT_NAME=devstoreaccount1\n"
        f"AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey={LOCAL_KEY};BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;\n"
    )
    result = cloud_pull(repo, map_file, pull_env)
    assert result.returncode == 0, result.stdout
    calls = [c["args"] for c in azcopy_calls(tmp_path)]
    assert len(calls) == 4
    down, up = calls[0], calls[1]
    assert down[1].startswith(f"https://sgdsaistageais1.blob.core.windows.net/{container(CLOUD_SITE, 'framework')}/*?") and down[1].endswith(SAS)
    assert up[1] == str(Path(down[2]) / "*") and up[2].startswith(f"http://127.0.0.1:10000/devstoreaccount1/{container(LOCAL_SITE, 'framework')}?")
    assert "--from-to=LocalBlob" in up and "--from-to=BlobBlob" not in down
    assert not Path(down[2]).exists()
    for secret in ("c2VjcmV0", LOCAL_KEY, "ZHN0LXNpZw"):
        assert secret not in result.stdout


def test_a_cloud_agent_never_lets_the_windows_import_add_a_firewall_rule(tmp_path, map_file, pull_env):
    pull_env.update({SAS_STAGE: SAS, "KYBER_CLOUD": "1"})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env)
    assert result.returncode == 1 and lines(result, "FAIL", "firewall") and "never adds a SQL firewall rule" in result.stdout
    assert "Leave -Platform at auto" in result.stdout
    assert "azure-access-setup.md" in result.stdout and not pull_calls(tmp_path)


@pytest.mark.parametrize("cloud", ["1", "0"])
def test_on_windows_auto_picks_kyber_s_import_only_on_a_cloud_agent(tmp_path, map_file, pull_env, sqlpackage, cloud):
    pull_env.update({SAS_STAGE: SAS, "KYBER_CLOUD": cloud, "OS": "Windows_NT"})
    repo = pull_checkout(tmp_path)
    result = cloud_pull(repo, map_file, pull_env, "-SqlPackage", str(sqlpackage), "--dry-run", platform="auto")
    assert result.returncode == 0, result.stdout
    [args] = pull_calls(tmp_path)
    if cloud == "1":
        assert lines(result, "OK", "platform") and "Windows cloud agent: Kyber imports over SQL authentication" in result.stdout
        assert args[-1] == "--skip-import" and (repo / "environment" / "cloud_sync" / "bin" / "sqlpackage" / "sqlpackage").exists()
    else:
        assert "--skip-import" not in args and not lines(result, "OK", "platform")


def test_the_preflight_on_a_windows_cloud_agent_checks_the_sql_auth_import(tmp_path, map_file, az_env):
    az_env.update(KYBER_CLOUD="1", OS="Windows_NT", STUB_AZ_SUBS=SUB)
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=True, env=az_env)  # pragma: allowlist secret
    assert "Windows cloud agent: cloud_pull.ps1 imports over SQL authentication" in result.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="the bootstrap is Linux only")
def test_the_preflight_on_linux_names_the_missing_team_secret_and_lets_the_bootstrap_fill_tools(tmp_path, map_file, az_env):
    env = {k: v for k, v in az_env.items() if k not in ("SITE_NAME", "OS", *FEED_TOKENS)}
    env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if not (Path(p) / "sqlpackage").exists())
    env["HOME"] = str(tmp_path / "home")
    result = check(checkout(tmp_path, None), map_file, offline=True, env=env, extra=["-Platform", "linux"])  # pragma: allowlist secret
    [fail] = lines(result, "FAIL", "team secrets")
    assert "XPF_PACKAGE_PAT" in fail and "team or environment secret" in fail
    assert lines(result, "WARN", "sqlpackage") and "cloud_pull.ps1 sets it up" in result.stdout


def test_a_cloud_agent_without_a_sas_never_lets_the_pull_add_a_storage_rule(tmp_path, map_file, pull_env, sqlpackage):
    with_graph(tmp_path, pull_env, [], {"kvaisqa2": "ok"})
    pull_env["KYBER_CLOUD"] = "1"
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, sqlpackage, "--skip-import")
    assert result.returncode == 1 and "never adds a storage network rule" in result.stdout and not pull_calls(tmp_path)


def test_a_cloud_agent_on_linux_with_a_sas_pulls(tmp_path, map_file, pull_env, sqlpackage):
    pull_env.update({SAS_STAGE: SAS, "KYBER_CLOUD": "1"})
    result = linux_pull(pull_checkout(tmp_path), map_file, pull_env, sqlpackage, "--skip-import")
    assert result.returncode == 0, result.stdout
    assert pull_calls(tmp_path)[0][-2:] == ["--skip-import", "--skip-container-copy"]


def test_the_preflight_on_a_cloud_agent_says_no_rule_is_added(tmp_path, map_file, az_env):
    az_env.update(KYBER_CLOUD="1", STUB_AZ_SUBS=SUB)
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = check(checkout(tmp_path, None), map_file, offline=False, env=az_env)
    assert lines(result, "OK", "firewall") and "adds no SQL firewall" in result.stdout and not lines(result, "ASK", "firewall")


def test_the_pull_targets_the_env_file_sql_server_when_the_environment_names_another(tmp_path, map_file, pull_env):
    pull_env.update({SAS_STAGE: SAS, "FRAMEWORK_DATABASE_RESOURCE": "SOMEWINDOWSPC"})
    result = cloud_pull(pull_checkout(tmp_path), map_file, pull_env, "--skip-import")
    assert result.returncode == 0, result.stdout
    assert lines(result, "WARN", "local target") and "FRAMEWORK_DATABASE_RESOURCE" in result.stdout and "SOMEWINDOWSPC" not in result.stdout
    assert (tmp_path / "pull.log.target").read_text() == "MYPC"


def test_a_trailing_semicolon_in_the_storage_connection_string_fails_the_preflight(tmp_path, map_file):
    repo = checkout(tmp_path, None)
    (repo / ".env").write_text("FRAMEWORK_DATABASE_RESOURCE=MYPC\nAZURE_STORAGE_CONNECTION_STRING='UseDevelopmentStorage=true;'\n")
    result = check(repo, map_file)
    assert lines(result, "FAIL", ".env") and "empty part" in result.stdout


def test_the_qa_gate_applies_before_the_pull(tmp_path, map_file, pull_env):
    repo = pull_checkout(tmp_path)
    (repo / ".env.cloud.prodenv-ais1").write_text("x=1\n")
    result = run(PULL, "-Xperiflow", str(repo), "-SourceEnv", "prodenv-ais1", "-ProjectIds", "12", "-Python", sys.executable, "-Map", str(map_file), "-Platform", "windows", env=pull_env)
    assert result.returncode == 1 and "marked kind: prod" in result.stdout and not pull_calls(tmp_path)


# cloud_pull.ps1 with several projects: names, one stack per environment, projects already in it skipped

STUB_ODBC = """import json, os
class Error(Exception):
    pass
class _Cursor:
    def __init__(self, conn_str):
        self.db = conn_str.split("DATABASE=")[1].split(";")[0]
        self.rows = []
    def execute(self, sql, *params):
        state = json.loads(os.environ["STUB_ODBC"])
        if "sys.databases" in sql:
            self.rows = [(d,) for d in state["databases"]]
        elif "WHERE Name" in sql:
            self.rows = [(i,) for i in state["cloud"].get(params[0], [])]
        else:
            self.rows = [(i,) for i in state["projects"]]
        return self
    def fetchall(self):
        return self.rows
class _Conn:
    def __init__(self, conn_str):
        self.conn_str = conn_str
    def cursor(self):
        return _Cursor(self.conn_str)
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        return False  # pragma: allowlist secret
def connect(conn_str, **kwargs):
    return _Conn(conn_str)
"""


def stacked_checkout(tmp_path: Path, env: dict[str, str], held: list[int], source_env: str = "aistage-ais1", cloud: dict | None = None) -> Path:
    repo = pull_checkout(tmp_path)
    (repo / "pyodbc.py").write_text(STUB_ODBC)
    record = repo / "environment" / "cloud_sync" / "work" / "kyber-stack.json"
    record.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
    if held:
        record.write_text(json.dumps({"sourceEnv": source_env, "projectIds": held}))
    env["STUB_ODBC"] = json.dumps({"databases": ["master", "Xperiflow", *(f"FOR_{i}" for i in held)], "projects": held, "cloud": cloud or {}})
    return repo


def multi_pull(repo: Path, map_file: Path, env: dict[str, str], tool: Path, projects: str, *extra: str):
    env = {k: v for k, v in env.items() if k.upper() != "OS"}
    return run(PULL, "-Xperiflow", str(repo), "-SourceEnv", "aistage-ais1", "-Projects", projects, "-Python", sys.executable, "-Map", str(map_file), "-Platform", "linux", "-SqlPackage", str(tool), "-NoBootstrap", *extra, env=env)


def test_linux_pulls_several_projects_into_one_stack_in_one_pull(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [])
    result = multi_pull(repo, map_file, pull_env, sqlpackage, "12,14", "--dry-run")
    assert result.returncode == 0, result.stdout
    plans = [l.split("acquire ")[1].split(".bacpac")[0] for l in result.stdout.splitlines() if l.startswith("OK    plan")]
    assert plans == ["sqldb-ds-AIS1-framework", "sqldb-ds-AIS1-datasources", "FOR_12", "FOR_14"]
    [args] = pull_calls(tmp_path)
    assert args[:4] == ["--source-env", "aistage-ais1", "--project-ids", "12,14"]


def test_linux_with_every_project_already_in_the_stack_imports_and_pulls_nothing(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [12, 14])
    result = multi_pull(repo, map_file, pull_env, sqlpackage, "14,12")
    assert result.returncode == 0, result.stdout
    assert "already in the local stack from aistage-ais1: [14, 12]" in result.stdout and "nothing to import or pull" in result.stdout
    assert not pull_calls(tmp_path) and not (tmp_path / "azcopy.log").exists() and "OK    import" not in result.stdout
    record = json.loads((repo / "environment" / "cloud_sync" / "work" / "kyber-stack.json").read_text())
    assert record["sourceEnv"] == "aistage-ais1" and record["projectIds"] == [14, 12]


def test_linux_adds_a_project_beside_the_stack_s_and_the_pull_keeps_them_all(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [12])
    (repo / "container.env").write_text("FRAMEWORK_DATABASE_RESOURCE='sql-server,1433'\n")
    result = multi_pull(repo, map_file, pull_env, sqlpackage, "14", "--dry-run")
    assert result.returncode == 0, result.stdout
    plans = [l.split("acquire ")[1].split(".bacpac")[0] for l in result.stdout.splitlines() if l.startswith("OK    plan")]
    assert plans == ["sqldb-ds-AIS1-framework", "sqldb-ds-AIS1-datasources", "FOR_14"]
    [args] = pull_calls(tmp_path)
    assert args[:4] == ["--source-env", "aistage-ais1", "--project-ids", "14,12"]
    assert "would point projects [14, 12] at sql-server,1433" in result.stdout


def test_a_stack_from_another_environment_is_replaced(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [12], source_env="aisqa2-ais2")
    result = multi_pull(repo, map_file, pull_env, sqlpackage, "12", "--dry-run")
    assert result.returncode == 0, result.stdout
    assert "holds aisqa2-ais2's framework and projects [12]" in result.stdout
    assert [l for l in result.stdout.splitlines() if "acquire FOR_12" in l]


def test_project_names_resolve_to_ids_before_the_pull(tmp_path, map_file, pull_env):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [], cloud={"PD_SAGE_FOR_proj_20261214_pb2t": [12]})
    result = run(PULL, "-Xperiflow", str(repo), "-SourceEnv", "aistage-ais1", "-Projects", "PD_SAGE_FOR_proj_20261214_pb2t", "-Python", sys.executable, "-Map", str(map_file), "-Platform", "windows", "--skip-import", env=pull_env)
    assert result.returncode == 0, result.stdout
    assert "PD_SAGE_FOR_proj_20261214_pb2t -> 12" in result.stdout
    assert pull_calls(tmp_path)[0][:4] == ["--source-env", "aistage-ais1", "--project-ids", "12"]
    assert not (repo / "environment" / "cloud_sync" / "work" / "kyber-stack.json").exists()


def test_an_unknown_project_name_stops_before_the_pull(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = stacked_checkout(tmp_path, pull_env, [])
    result = multi_pull(repo, map_file, pull_env, sqlpackage, "12,Nope")
    assert result.returncode == 1 and lines(result, "FAIL", "projects") and "no project named 'Nope'" in result.stdout
    assert not pull_calls(tmp_path)


def test_a_finished_linux_pull_records_the_stack(tmp_path, map_file, pull_env, sqlpackage):
    pull_env[SAS_STAGE] = SAS
    repo = pull_checkout(tmp_path)
    result = linux_pull(repo, map_file, pull_env, sqlpackage, "--skip-import")
    assert result.returncode == 0, result.stdout
    record = json.loads((repo / "environment" / "cloud_sync" / "work" / "kyber-stack.json").read_text())
    assert record["sourceEnv"] == "aistage-ais1" and record["projectIds"] == [12]
