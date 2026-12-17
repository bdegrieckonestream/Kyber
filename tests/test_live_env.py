"""Tests for skills/synapse-live-env: live_env.ps1 (setup, restore, check, start) against fake Synapse checkouts,
a test environments map and a stub az, so no test needs Azure or a live environment. The Node helpers
(discover_app.mjs, sign_in.mjs) run against a real Synapse checkout's node_modules when KYBER_TEST_SYNAPSE names one,
with a fake OneStream platform and a fake Synapse; otherwise they skip."""

from __future__ import annotations

import base64
import http.server
import json
import os
import shutil
import ssl
import struct
import subprocess
import threading
import uuid
from pathlib import Path

import pytest

SKILL = Path(__file__).parent.parent / "skills" / "synapse-live-env"
SCRIPT = SKILL / "scripts" / "live_env.ps1"
SHIM = SKILL / "scripts" / "live_env.sh"
SHIPPED_MAP = SKILL / "live-environments.json"
pwsh = shutil.which("pwsh")
needs_pwsh = pytest.mark.skipif(pwsh is None, reason="needs pwsh")

SECRET = "ois-client-s3cret-never-printed"  # pragma: allowlist secret
APP_ID = "7a1eb66d-447a-4add-9951-b08fd8fc0207"
MAP = {
    "defaults": {
        "siteOrigin": "https://{site}",
        "backendUrl": "https://{site}/xperiflow/{instance}",
        "oisWellKnown": "https://{site}/OneStreamIS/.well-known/openid-configuration",
        "oisClientId": "xperiflow.synapse",
        "oisScopes": "openid profile",
        "vault": "kv-cust-{siteName}",
        "secret": "XF-SYNAPSE-SECRET",  # pragma: allowlist secret
        "application": "{instance}",
        "appUniqueId": None,
    },
    "environments": {
        "envq": {"kind": "qa", "site": "envq.example.com", "instance": "ais3", "appUniqueId": APP_ID},  # pragma: allowlist secret
        "other": {"kind": "qa", "site": "other.example.com", "instance": "ais9", "application": "Production"},  # pragma: allowlist secret
        "prod-env": {"kind": "prod", "site": "customer.example.com", "instance": "ais1"},  # pragma: allowlist secret
    },
}

STUB_AZ = r"""#!/bin/sh
echo "$*" >> "$STUB_AZ_LOG"
case "$1 $2" in
  "account show") [ -n "$STUB_AZ_USER" ] && echo "$STUB_AZ_USER" && exit 0; exit 1 ;;
  "login --service-principal") exit 0 ;;
  "logout --username") exit 0 ;;
  "keyvault secret")
    [ -n "$STUB_AZ_MISSING" ] && case "$*" in *"$STUB_AZ_MISSING"*) echo "ERROR: (SecretNotFound) A secret with (name/id) $STUB_AZ_MISSING was not found in this key vault." >&2; exit 1 ;; esac
    [ "$STUB_AZ_VAULT" = firewall ] && { echo "ERROR: (Forbidden) Client address is not authorized and caller is not a trusted service. ForbiddenByFirewall" >&2; exit 1; }
    [ "$STUB_AZ_VAULT" = 403 ] && { echo "ERROR: (Forbidden) Caller is not authorized to perform action on resource. ForbiddenByRbac" >&2; exit 1; }
    case "$*" in *"--query value"*) echo "$STUB_AZ_SECRET" ;; *) echo "https://vault/secrets/XF-SYNAPSE-SECRET/abc" ;; esac
    exit 0 ;;
esac
exit 1
"""


def make_synapse(tmp_path: Path, style: str = "path") -> Path:
    repo = tmp_path / "synapse"
    store = repo / "src" / "lib" / "storage"
    store.mkdir(parents=True)  # pragma: allowlist secret
    (repo / "package.json").write_text('{"name": "synapse"}\n')
    reads = "process.env.SYNAPSE_LOCAL_MAPPING_PATH?.trim() || DEFAULT" if style == "path" else "DEFAULT_LOCAL_MAPPING_PATH"
    (store / "local-mapping-store.ts").write_text(f"export function getLocalMappingPath() {{ return {reads}; }}\n")
    fixtures = repo / "dev-fixtures"
    fixtures.mkdir()
    (fixtures / "application-backend-mapping.json").write_text(
        json.dumps({"version": 1, "updatedAt": "2026-01-01T00:00:00.000Z", "mappings": {"OneStream_AISDevelopment_v930": {"backendUrl": "http://127.0.0.1:8000"}}}, indent=2) + "\n"  # pragma: allowlist secret
    )
    return repo


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "live-environments.json"
    path.write_text(json.dumps(MAP))
    return path


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "az").write_text(STUB_AZ)
    (bin_dir / "az").chmod(0o755)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "OIS_", "LIVE_ENV_"))}
    base.update(PATH=f"{bin_dir}{os.pathsep}{base['PATH']}", STUB_AZ_LOG=str(tmp_path / "az.log"), STUB_AZ_SECRET=SECRET, STUB_EGRESS_IP="3.41.220.95", STUB_CURSOR_IPS="offline")
    return base


def live(action: str, repo: Path, map_file: Path | None, env: dict[str, str], *extra: str, environment: str | None = "envq", script: Path = SCRIPT):
    args = [action, "-Synapse", str(repo), *(["-Environment", environment] if environment else []), *(["-Map", str(map_file)] if map_file else []), *extra]
    cmd = ["bash", str(script), *args] if script.suffix == ".sh" else [pwsh, "-NoProfile", "-File", str(script), *args]
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", env=env, timeout=120)


def fake_node(tmp_path: Path, version: str) -> None:
    node = tmp_path / "bin" / "node"
    node.write_text(f'#!/bin/sh\necho "{version}"\n')
    node.chmod(0o755)


def env_file(repo: Path) -> dict[str, str]:
    return dict(l.split("=", 1) for l in (repo / ".env.local").read_text().splitlines() if l and not l.startswith("#"))


def lines(result: subprocess.CompletedProcess, level: str, what: str) -> list[str]:
    return [l for l in result.stdout.splitlines() if l.startswith(level) and what in l]


# setup and restore


@needs_pwsh
def test_setup_writes_env_local_and_mapping_from_the_secret_variable_and_restore_puts_the_original_back(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    original = "BACKEND_URL=http://127.0.0.1:8000\nUSE_DEV_AUTH=true\n"  # pragma: allowlist secret
    (repo / ".env.local").write_text(original)
    result = live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET))
    assert result.returncode == 0, result.stdout
    assert SECRET not in result.stdout and lines(result, "OK", "OIS client secret") and "OIS_CLIENT_SECRET_ENVQ" in result.stdout
    values = env_file(repo)
    assert values["USE_DEV_AUTH"] == "false" and values["OIS_CLIENT_SECRET"] == SECRET  # pragma: allowlist secret
    assert values["BACKEND_URL"] == "https://envq.example.com/xperiflow/ais3"
    assert values["OIS_WELL_KNOWN"] == "https://envq.example.com/OneStreamIS/.well-known/openid-configuration"
    assert values["NEXTAUTH_URL"] == "https://localhost:3000/api/auth" and values["SYNAPSE_DEV_APPLICATION"] == "ais3"  # pragma: allowlist secret
    for blank in ("ONESTREAM_CLOUD_SITE_ORIGIN", "SYNAPSE_REQUIRE_APPLICATION", "AZURE_STORAGE_CONNECTION_STRING", "AZURE_STORAGE_ACCOUNT_NAME", "OIS_TOKEN_URL", "DASH_BASE_URL"):
        assert values[blank] == "", blank
    assert len(values["AUTH_SECRET"]) == 64
    mapping_path = Path(values["SYNAPSE_LOCAL_MAPPING_PATH"])
    assert mapping_path == repo / ".env.kyber-live" / "mapping.json"
    mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
    assert mapping["version"] == 1 and mapping["updatedAt"].endswith("Z")
    assert mapping["mappings"] == {"ais3": {"backendUrl": "https://envq.example.com/xperiflow/ais3", "appUniqueId": APP_ID}}
    assert not mapping_path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert oct((repo / ".env.local").stat().st_mode & 0o777) == "0o600"
    assert json.loads((repo / "dev-fixtures" / "application-backend-mapping.json").read_text())["mappings"].keys() == {"OneStream_AISDevelopment_v930"}  # pragma: allowlist secret

    restored = live("restore", repo, None, env, environment=None)
    assert restored.returncode == 0, restored.stdout
    assert (repo / ".env.local").read_text() == original
    assert not (repo / ".env.kyber-live").exists()


@needs_pwsh
def test_an_older_branch_gets_the_entry_in_the_fixture_and_restore_makes_it_byte_identical(tmp_path, map_file, env):
    repo = make_synapse(tmp_path, style="fixture")
    fixture = repo / "dev-fixtures" / "application-backend-mapping.json"
    before = fixture.read_bytes()
    result = live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET))
    assert result.returncode == 0, result.stdout
    mappings = json.loads(fixture.read_text())["mappings"]
    assert mappings["ais3"]["appUniqueId"] == APP_ID and "OneStream_AISDevelopment_v930" in mappings  # pragma: allowlist secret
    assert "SYNAPSE_LOCAL_MAPPING_PATH" not in env_file(repo)
    assert live("restore", repo, None, env, environment=None).returncode == 0
    assert fixture.read_bytes() == before and not (repo / ".env.local").exists()


@needs_pwsh
def test_switching_environments_keeps_the_first_backup_and_an_entry_without_app_id_warns(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    (repo / ".env.local").write_text("MINE=1\n")
    assert live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET)).returncode == 0
    auth_secret = env_file(repo)["AUTH_SECRET"]
    second = live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_OTHER=SECRET), environment="other")
    assert second.returncode == 0, second.stdout
    assert lines(second, "WARN", "appUniqueId") and "discover" in second.stdout
    values = env_file(repo)
    assert values["SYNAPSE_DEV_APPLICATION"] == "Production" and values["AUTH_SECRET"] == auth_secret
    assert json.loads(Path(values["SYNAPSE_LOCAL_MAPPING_PATH"]).read_text())["mappings"] == {"Production": {"backendUrl": "https://other.example.com/xperiflow/ais9"}}
    assert live("restore", repo, None, env, environment=None).returncode == 0
    assert (repo / ".env.local").read_text() == "MINE=1\n"


@needs_pwsh
def test_without_the_variable_the_secret_comes_from_the_vault_without_printing_it(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    result = live("setup", repo, map_file, dict(env, STUB_AZ_USER="dev@example.com"))
    assert result.returncode == 0, result.stdout
    assert env_file(repo)["OIS_CLIENT_SECRET"] == SECRET and SECRET not in result.stdout  # pragma: allowlist secret
    assert "kv-cust-envq/XF-SYNAPSE-SECRET" in result.stdout
    assert "--vault-name kv-cust-envq --name XF-SYNAPSE-SECRET" in (tmp_path / "az.log").read_text()


@needs_pwsh
def test_the_service_principal_signs_in_only_when_no_az_login_and_signs_out_after(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    sp = dict(env, AZURE_CLIENT_ID="sp-id", AZURE_CLIENT_SECRET="sp-secret", AZURE_TENANT_ID="tenant")  # pragma: allowlist secret
    result = live("setup", repo, map_file, sp)
    assert result.returncode == 0, result.stdout
    log = (tmp_path / "az.log").read_text()
    assert "login --service-principal" in log and "logout --username sp-id" in log and "sp-secret" not in result.stdout


@needs_pwsh
def test_a_403_names_the_role_and_the_cursor_secret_and_writes_nothing(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    result = live("setup", repo, map_file, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_VAULT="403"))
    assert result.returncode == 1
    assert lines(result, "FAIL", "Key Vault Secrets User on kv-cust-envq") and "OIS_CLIENT_SECRET_ENVQ" in result.stdout
    assert not (repo / ".env.local").exists() and not (repo / ".env.kyber-live").exists()


@needs_pwsh
def test_no_variable_and_no_azure_sign_in_fails_with_both_fixes(tmp_path, map_file, env):
    result = live("setup", make_synapse(tmp_path), map_file, env)
    assert result.returncode == 1 and lines(result, "FAIL", "OIS_CLIENT_SECRET_ENVQ is not set") and "az login" in result.stdout


@needs_pwsh
@pytest.mark.parametrize("name, why", [("prod-env", "not marked kind: qa"), ("missing", "has no entry")])  # pragma: allowlist secret
def test_customer_and_unknown_environments_are_refused(tmp_path, map_file, env, name, why):
    repo = make_synapse(tmp_path)
    result = live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_PROD_ENV=SECRET, OIS_CLIENT_SECRET_MISSING=SECRET), environment=name)
    assert result.returncode == 1 and lines(result, "FAIL", why)
    assert not (repo / ".env.local").exists()


@needs_pwsh
def test_restore_without_setup_leaves_a_developer_env_local_alone(tmp_path, env):
    repo = make_synapse(tmp_path)
    (repo / ".env.local").write_text("MINE=1\n")
    result = live("restore", repo, None, env, environment=None)
    assert result.returncode == 0 and (repo / ".env.local").read_text() == "MINE=1\n"


# check


@needs_pwsh
def test_offline_check_reports_the_secret_source_and_a_missing_app_id(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    ok = live("check", repo, map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), "-Offline")
    assert ok.returncode == 0, ok.stdout
    assert lines(ok, "OK", "OIS client secret") and lines(ok, "OK", "appUniqueId") and SECRET not in ok.stdout
    other = live("check", repo, map_file, env, "-Offline", environment="other")
    assert other.returncode == 0 and lines(other, "WARN", "appUniqueId") and lines(other, "WARN", "kv-cust-other")


@needs_pwsh
def test_check_reads_vault_access_for_existence_only(tmp_path, env):
    local = {"defaults": MAP["defaults"], "environments": {"local": {"kind": "qa", "site": "127.0.0.1:9", "instance": "ais1", "vault": "kv-test"}}}  # pragma: allowlist secret
    map_file = tmp_path / "local.json"
    map_file.write_text(json.dumps(local))
    result = live("check", make_synapse(tmp_path), map_file, dict(env, STUB_AZ_USER="dev@example.com"), environment="local")
    log = (tmp_path / "az.log").read_text()
    assert "--query id" in log and "--query value" not in log
    assert lines(result, "OK", "falls back to kv-test/XF-SYNAPSE-SECRET") and lines(result, "FAIL", "backend")
    denied = live("check", make_synapse(tmp_path / "b"), map_file, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_VAULT="403"), environment="local")
    assert denied.returncode == 1 and lines(denied, "FAIL", "Key Vault Secrets User on kv-test")


@needs_pwsh
def test_check_prints_the_egress_ip_and_flags_one_outside_the_allowlisted_blocks(tmp_path, map_file, env):
    inside = live("check", make_synapse(tmp_path), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), environment="envq")
    assert lines(inside, "OK", "3.41.220.95 is in 3.41.220.64/26")
    outside = live("check", make_synapse(tmp_path / "b"), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET, STUB_EGRESS_IP="3.41.221.4"), environment="envq")
    assert lines(outside, "WARN", "3.41.221.4 is outside the allowlisted Cursor blocks")
    offline = live("check", make_synapse(tmp_path / "c"), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), "-Offline")
    assert "3.41.220.95" not in offline.stdout


@needs_pwsh
def test_the_cursor_secret_is_the_primary_path_and_a_vault_firewall_403_says_so(tmp_path, map_file, env):
    ok = live("check", make_synapse(tmp_path), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), "-Offline")
    assert lines(ok, "OK", "from the Cursor secret OIS_CLIENT_SECRET_ENVQ (the primary path")
    blocked = live("setup", make_synapse(tmp_path / "b"), map_file, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_VAULT="firewall"))
    [line] = lines(blocked, "FAIL", "OIS client secret")
    assert "ForbiddenByFirewall on kv-cust-envq" in line and "Set OIS_CLIENT_SECRET_ENVQ as a Cursor secret (the primary path)" in line
    denied = live("setup", make_synapse(tmp_path / "c"), map_file, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_VAULT="403"))
    [line] = lines(denied, "FAIL", "OIS client secret")
    assert "ForbiddenByRbac" in line and "Owner or User Access Administrator" in line and "scoped to the secret XF-SYNAPSE-SECRET" in line


@needs_pwsh
def test_the_vault_fallbacks_are_the_kvaisqa2_copy_then_the_environments_vault(tmp_path, env):
    doc = dict(MAP, defaults=dict(MAP["defaults"], copyVault="kvaisqa2", copySecret="OIS-CLIENT-SECRET-{KEY}"))
    map_file = tmp_path / "copy.json"
    map_file.write_text(json.dumps(doc))
    copy = live("setup", make_synapse(tmp_path / "a"), map_file, dict(env, STUB_AZ_USER="dev@example.com"))
    assert copy.returncode == 0, copy.stdout
    assert lines(copy, "OK", "from kvaisqa2/OIS-CLIENT-SECRET-ENVQ") and SECRET not in copy.stdout
    assert "--vault-name kv-cust-envq" not in (tmp_path / "az.log").read_text()
    own = live("setup", make_synapse(tmp_path / "b"), map_file, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_MISSING="OIS-CLIENT-SECRET-ENVQ"))
    assert own.returncode == 0, own.stdout
    assert lines(own, "OK", "from kv-cust-envq/XF-SYNAPSE-SECRET")
    env_var = live("check", make_synapse(tmp_path / "c"), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), "-Offline")
    assert lines(env_var, "OK", "from the Cursor secret OIS_CLIENT_SECRET_ENVQ")
    offline = live("check", make_synapse(tmp_path / "d"), map_file, env, "-Offline")
    assert "falls back to OIS-CLIENT-SECRET-ENVQ in kvaisqa2, then XF-SYNAPSE-SECRET in kv-cust-envq" in offline.stdout


# start


@needs_pwsh
def test_start_removes_every_variable_env_local_sets_from_the_process_and_clears_next(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    assert live("setup", repo, map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET)).returncode == 0
    (repo / ".next").mkdir()
    dump = tmp_path / "npx-env.txt"
    (tmp_path / "bin" / "npx").write_text(f'#!/bin/sh\necho "$*" > {dump}.args\nenv > {dump}\n')
    (tmp_path / "bin" / "npx").chmod(0o755)
    fake_node(tmp_path, "v24.11.0")
    injected = dict(env, OIS_CLIENT_SECRET="vm-injected", OIS_WELL_KNOWN="https://localhost:44387/x", BACKEND_URL="http://wrong", NEXTAUTH_URL="http://wrong", AZURE_STORAGE_CONNECTION_STRING="x", USE_DEV_AUTH="true", KEEP_ME="1")  # pragma: allowlist secret
    result = live("start", repo, None, injected, environment=None)
    assert result.returncode == 0, result.stdout
    seen = dict(l.split("=", 1) for l in dump.read_text().splitlines() if "=" in l)
    for name in ("OIS_CLIENT_SECRET", "OIS_WELL_KNOWN", "BACKEND_URL", "NEXTAUTH_URL", "AZURE_STORAGE_CONNECTION_STRING", "USE_DEV_AUTH"):
        assert name not in seen, name
    assert seen["KEEP_ME"] == "1"
    assert Path(f"{dump}.args").read_text().split() == ["next", "dev", "--experimental-https", "-p", "3000"]
    assert not (repo / ".next").exists()


@needs_pwsh
def test_start_refuses_a_node_other_than_24_and_check_warns_with_the_hint(tmp_path, map_file, env):
    repo = make_synapse(tmp_path)
    secret_env = dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET)
    assert live("setup", repo, map_file, secret_env).returncode == 0
    (tmp_path / "bin" / "npx").write_text(f"#!/bin/sh\ntouch {tmp_path / 'npx-ran'}\n")
    (tmp_path / "bin" / "npx").chmod(0o755)
    fake_node(tmp_path, "v22.20.0")
    result = live("start", repo, None, env, environment=None)
    assert result.returncode == 1 and lines(result, "FAIL", "node") and "v22.20.0" in result.stdout and "Node 24" in result.stdout
    assert "nvm" in result.stdout and "C:\\Program Files\\nodejs" in result.stdout
    assert not (tmp_path / "npx-ran").exists()
    check = live("check", repo, map_file, secret_env, "-Offline")
    assert check.returncode == 0 and lines(check, "WARN", "node") and "start needs Node 24" in check.stdout


@needs_pwsh
def test_start_refuses_a_checkout_that_was_not_set_up(tmp_path, env):
    result = live("start", make_synapse(tmp_path), None, env, environment=None)
    assert result.returncode == 1 and lines(result, "FAIL", "run setup first")


@needs_pwsh
def test_the_bash_entry_point_runs_the_same_script(tmp_path, map_file, env):
    result = live("check", make_synapse(tmp_path), map_file, dict(env, OIS_CLIENT_SECRET_ENVQ=SECRET), "-Offline", script=SHIM)
    assert result.returncode == 0 and lines(result, "OK", "environment")


# the shipped map


def test_the_shipped_map_has_aistage_first_and_wandb1_and_holds_no_secret():
    doc = json.loads(SHIPPED_MAP.read_text())
    envs = doc["environments"]
    assert list(envs)[:2] == ["aistage-ais1", "wandb1-ais3"]
    assert all(e["kind"] == "qa" for e in envs.values())  # pragma: allowlist secret
    assert envs["aistage-ais1"]["site"] == "aistage.onestreamtest.com" and envs["aistage-ais1"]["instance"] == "ais1"
    assert envs["aistage-ais1"]["application"] == "Production" and envs["aistage-ais1"]["appUniqueId"] is None
    assert envs["wandb1-ais3"]["appUniqueId"] == APP_ID
    assert doc["defaults"]["vault"] == "kv-cust-{siteName}" and doc["defaults"]["secret"] == "XF-SYNAPSE-SECRET"  # pragma: allowlist secret
    text = SHIPPED_MAP.read_text()
    assert "OIS_CLIENT_SECRET=" not in text and "AUTH_SECRET" not in text


@needs_pwsh
def test_the_shipped_map_resolves_aistage_to_its_backend_vault_and_application(tmp_path, env):
    repo = make_synapse(tmp_path)
    result = live("setup", repo, None, dict(env, OIS_CLIENT_SECRET_AISTAGE_AIS1=SECRET), environment="aistage-ais1")
    assert result.returncode == 0, result.stdout
    values = env_file(repo)
    assert values["BACKEND_URL"] == "https://aistage.onestreamtest.com/xperiflow/ais1"
    assert values["OIS_WELL_KNOWN"] == "https://aistage.onestreamtest.com/OneStreamIS/.well-known/openid-configuration"
    assert values["OIS_CLIENT_ID"] == "xperiflow.synapse" and values["SYNAPSE_DEV_APPLICATION"] == "Production"
    no_var = live("setup", make_synapse(tmp_path / "b"), None, dict(env, STUB_AZ_USER="dev@example.com", STUB_AZ_VAULT="403"), environment="aistage-ais1")
    assert lines(no_var, "FAIL", "Key Vault Secrets User on kv-cust-aistage") and "OIS_CLIENT_SECRET_AISTAGE_AIS1" in no_var.stdout


# Node helpers against a real Synapse checkout (KYBER_TEST_SYNAPSE)

SYNAPSE = Path(os.environ.get("KYBER_TEST_SYNAPSE", "/nonexistent"))
node = shutil.which("node")
needs_synapse = pytest.mark.skipif(not (node and (SYNAPSE / "node_modules" / "jiti").exists()), reason="needs KYBER_TEST_SYNAPSE with node_modules")


def dotnet_string(value: str) -> bytes:
    data, out, n = value.encode(), bytearray(), len(value.encode())
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out) + data


def session_info_xfbytes(app: str, app_id: str) -> str:
    """The SessionInfo layout of Synapse's parse-session-info-xfbytes.test.ts (platform 9.4, no hash slot)."""
    i32 = lambda v: struct.pack("<i", v)
    guid = lambda g: uuid.UUID(g).bytes_le
    auth = i32(0) + guid("11111111-1111-1111-1111-111111111111") + dotnet_string("test-user") + guid("22222222-2222-2222-2222-222222222222") + bytes(8)
    payload = (
        i32(0) + dotnet_string("https://example.com/OneStreamApp") + auth + dotnet_string(app) + guid(app_id) + dotnet_string("en-US") + i32(3)
        + guid("33333333-3333-3333-3333-333333333333") + i32(7) + i32(202608) + b"".join(i32(i + 1) for i in range(19))
    )
    return base64.b64encode(payload).decode()


class FakePlatform(http.server.BaseHTTPRequestHandler):
    apps: list[str] = []
    app_ids: dict[str, str] = {}
    seen: list[tuple[str, str]] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakePlatform.seen.append((self.path, self.headers.get("Authorization", "")))
        if self.path.startswith("/api/Authentication/Logon"):
            out = {"Authorized applications": FakePlatform.apps, "Logon SessionInfo": {"XfBytes": "bG9nb24="}}
        else:
            name = body["ApplicationName"]
            out = {"Application SessionInfo": {"XfBytes": session_info_xfbytes(name, FakePlatform.app_ids[name])}}
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def serve(handler, context: ssl.SSLContext | None = None) -> tuple[http.server.HTTPServer, int]:
    server = http.server.HTTPServer(("127.0.0.1", 0), handler)
    if context:
        server.socket = context.wrap_socket(server.socket, server_side=True)  # pragma: allowlist secret
    threading.Thread(target=server.serve_forever, daemon=True).start()  # pragma: allowlist secret
    return server, server.server_address[1]


def encode_session(secret: str, access_token: str) -> str:
    js = (
        "const {createRequire}=require('node:module');const path=require('node:path');"
        f"const syn={json.dumps(str(SYNAPSE))};const req=createRequire(path.join(syn,'package.json'));"
        "const {createJiti}=req('jiti');const jiti=createJiti(path.join(syn,'package.json'));"
        f"jiti.import('next-auth/jwt').then(m=>m.encode({{token:{{sub:'u1',accessToken:{json.dumps(access_token)},accessTokenExpiry:Date.now()+3600e3}},secret:{json.dumps(secret)}}})).then(t=>process.stdout.write(t));"
    )
    return subprocess.run([node, "-e", js], capture_output=True, text=True, check=True, timeout=60).stdout  # pragma: allowlist secret


def discover_setup(tmp_path: Path, port: int, application: str) -> tuple[Path, Path]:
    state_dir = tmp_path / "synapse-live" / ".env.kyber-live"
    state_dir.mkdir(parents=True)  # pragma: allowlist secret
    mapping = state_dir / "mapping.json"
    mapping.write_text(json.dumps({"version": 1, "updatedAt": "2026-01-01T00:00:00.000Z", "mappings": {application: {"backendUrl": "https://site/xperiflow/ais1"}}}))
    state = {"env": "envq", "port": 3000, "siteOrigin": f"http://127.0.0.1:{port}", "backendUrl": "https://site/xperiflow/ais1", "application": application, "mappingPath": str(mapping)}
    (state_dir / "state.json").write_text(json.dumps(state))
    secret = "a" * 64  # pragma: allowlist secret
    (state_dir.parent / ".env.local").write_text(f"AUTH_SECRET={secret}\nSYNAPSE_DEV_APPLICATION={application}\n")
    cookie = {"name": "__Secure-next-auth.session-token", "value": encode_session(secret, "ois-access-token-xyz"), "domain": "localhost", "path": "/"}
    (state_dir / "storage-state.json").write_text(json.dumps({"cookies": [cookie], "origins": []}))
    return state_dir / "state.json", mapping


def discover(state: Path) -> subprocess.CompletedProcess:
    return subprocess.run([node, str(SKILL / "scripts" / "discover_app.mjs"), "--synapse", str(SYNAPSE), "--state", str(state)], capture_output=True, text=True, timeout=120)  # pragma: allowlist secret


@needs_synapse
def test_discover_reads_the_app_id_through_synapse_code_and_writes_it_into_the_mapping(tmp_path):
    FakePlatform.apps, FakePlatform.app_ids, FakePlatform.seen = ["Production", "Sandbox"], {"Production": APP_ID}, []
    server, port = serve(FakePlatform)
    try:
        state, mapping = discover_setup(tmp_path, port, "Production")
        result = discover(state)
    finally:
        server.shutdown()
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"APP_UNIQUE_ID={APP_ID.upper()}" in result.stdout and "Production, Sandbox" in result.stdout
    assert json.loads(mapping.read_text())["mappings"]["Production"] == {"backendUrl": "https://site/xperiflow/ais1", "appUniqueId": APP_ID.upper()}
    assert [p.split("?")[0] for p, _ in FakePlatform.seen] == ["/api/Authentication/Logon", "/api/Application/OpenApplication"]
    assert all(auth == "Bearer ois-access-token-xyz" for _, auth in FakePlatform.seen)
    assert "ois-access-token-xyz" not in result.stdout + result.stderr


@needs_synapse
def test_discover_switches_to_the_only_authorized_application_and_updates_env_local(tmp_path):
    FakePlatform.apps, FakePlatform.app_ids, FakePlatform.seen = ["Prod2"], {"Prod2": APP_ID}, []
    server, port = serve(FakePlatform)
    try:
        state, mapping = discover_setup(tmp_path, port, "Production")
        result = discover(state)
    finally:
        server.shutdown()
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(mapping.read_text())["mappings"] == {"Prod2": {"backendUrl": "https://site/xperiflow/ais1", "appUniqueId": APP_ID.upper()}}
    assert "SYNAPSE_DEV_APPLICATION=Prod2" in (state.parent.parent / ".env.local").read_text()
    assert json.loads(state.read_text())["application"] == "Prod2"


@needs_synapse
def test_discover_without_a_saved_session_says_to_sign_in(tmp_path):
    state, _ = discover_setup(tmp_path, 1, "Production")
    (state.parent / "storage-state.json").unlink()
    result = discover(state)
    assert result.returncode == 1 and "live_env sign-in" in result.stdout


class FakeSynapse(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/auth/session"):
            data, cookies = b'{"user": {"name": "qa"}}', []
        else:
            data = b"<html><body>chat</body></html>"
            cookies = ["__Secure-next-auth.session-token=signed-in; Path=/; Secure; HttpOnly", "synapse-application=OtherApp; Path=/; Secure"]
        self.send_response(200)
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@needs_synapse
@pytest.mark.skipif(shutil.which("openssl") is None, reason="needs openssl")
def test_sign_in_saves_the_session_without_the_stale_synapse_application_cookie(tmp_path):
    if not (SYNAPSE / "node_modules" / "@playwright" / "test").exists():
        pytest.skip("needs @playwright/test in the Synapse checkout")
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert), "-days", "1"], check=True, capture_output=True)  # pragma: allowlist secret
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server, port = serve(FakeSynapse, context)
    state_dir = tmp_path / "s" / ".env.kyber-live"
    state_dir.mkdir(parents=True)  # pragma: allowlist secret
    (state_dir / "state.json").write_text(json.dumps({"env": "envq", "port": port, "siteOrigin": "https://envq.example.com"}))
    try:
        result = subprocess.run(
            [node, str(SKILL / "scripts" / "sign_in.mjs"), "--synapse", str(SYNAPSE), "--state", str(state_dir / "state.json"), "--playwright-dir", str(SYNAPSE), "--headless", "--timeout-min", "1"],
            capture_output=True, text=True, timeout=180,  # pragma: allowlist secret
        )
    finally:
        server.shutdown()
    assert result.returncode == 0, result.stdout + result.stderr
    names = {c["name"] for c in json.loads((state_dir / "storage-state.json").read_text())["cookies"]}
    assert "__Secure-next-auth.session-token" in names and "synapse-application" not in names
    assert "signed-in" not in result.stdout
