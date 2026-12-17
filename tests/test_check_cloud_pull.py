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


def test_a_private_endpoint_warns_the_pull_may_not_reach_it(tmp_path, map_file, az_env):
    dns(az_env, **{"sql-ds-aisqa2-ais2.database.windows.net": "privatelink", "sgdsaisqa2ais2.blob.core.windows.net": "privatelink"})
    with_graph(tmp_path, az_env, [], {"kvaisqa2": "ok"})
    result = secrets("write", checkout(tmp_path, None), map_file, "aisqa2-ais2", az_env)
    assert result.returncode == 0, result.stdout
    assert lines(result, "WARN", "cloud sql") and "private endpoint" in result.stdout
    assert lines(result, "WARN", "cloud storage") and "--copy-via-caller-vm" in result.stdout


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
    assert "keyvault" not in log and "rest --method" not in log and SECRET not in result.stdout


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


def test_the_shipped_map_holds_hints_only():
    shipped = json.loads((SKILL / "environments.json").read_text())["environments"]
    assert shipped["aisqa2-ais2"]["vault"] == "kvaisqa2" and shipped["aisqa2-ais2"]["secrets"] == SECRET_NAMES
    aistage = shipped["aistage-ais1"]
    assert aistage["vault"] == "kv-cs-aistage-ais1"
    assert aistage["secrets"] == {"CLOUD_SQL_USER": "XPERIFLOW-SQL-USER", "CLOUD_SQL_PASSWORD": "XPERIFLOW-SQL-PASSWORD"}
    assert shipped["stulab26-ais1"]["kind"] != "qa"  # pragma: allowlist secret
    for name, entry in shipped.items():
        assert entry.get("kind"), name
        assert "CLOUD_AZURE_SUBSCRIPTION_ID" not in entry.get("values", {}), "the subscription ID is never committed"
