"""Tests for skills/xpf-cloud-pull/scripts/linux_bootstrap.py through a fake shell: which secrets it asks for, what it
installs and starts, the env files it writes, and that a dry run changes nothing. No test needs Docker, sudo or apt."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull" / "scripts" / "linux_bootstrap.py"
spec = importlib.util.spec_from_file_location("linux_bootstrap", SCRIPT)
lb = importlib.util.module_from_spec(spec)
sys.modules["linux_bootstrap"] = lb
spec.loader.exec_module(lb)

AZURITE_KEY = "Eby8vdM0" + "x" * 80
EXAMPLE = """APIM_DC_PRIMARY_KEY='{{APIM_DC_PRIMARY_KEY}}'
AZURE_CLIENT_ID='{{AZURE_CLIENT_ID}}'
AZURE_STORAGE_ACCOUNT_NAME='{{AZURE_STORAGE_ACCOUNT_NAME}}'
AZURE_STORAGE_CONNECTION_STRING='{{AZURE_STORAGE_CONNECTION_STRING}}'
SITE_NAME='ais-local-{{USERNAME}}.onestreamtest.com-AIS1'
MSSQL_HOST=sql-server
MSSQL_SA_PASSWORD='replace-with-local-password'
SQL_PASSWORD='replace-with-local-password'
FRAMEWORK_DATABASE_RESOURCE=sql-server,1433
DATASOURCES_DATABASE_RESOURCE=sql-server,1433
"""
SECRETS = {"SITE_NAME": "ais-local-ben.onestreamtest.com-AIS1", "UV_PUBLISH_TOKEN": "feed-token-value", "AZURE_CLIENT_ID": "client-id-value"}
READY_TOOLS = {"docker", "az", "pwsh", "unzip", "curl", "azcopy", "uv", "sudo", "sqlpackage"}
READY_PATHS = {"/opt/microsoft/msodbcsql18", "/opt/mssql-tools18/bin/sqlcmd"}
PROJECTS = json.dumps({"success": True, "data": {"datatable": {"data": [{"ID": 13}, {"ID": 14}]}}})  # pragma: allowlist secret
TOKEN_OK = (200, json.dumps({"token_type": "Bearer", "access_token": "token-value"}))  # pragma: allowlist secret
SP_SECRET = "sp-secret-value"  # pragma: allowlist secret
SP = {"AZURE_CLIENT_ID": "client-id-value", "AZURE_TENANT_ID": "tenant-value", "AZURE_CLIENT_SECRET": SP_SECRET}


def refused(*codes: int, error: str = "invalid_client", status: int = 401) -> tuple[int, str]:
    return status, json.dumps({"error": error, "error_description": f"AADSTS{codes[0]}: refused", "error_codes": list(codes)})


class FakeShell(lb.IShell):
    def __init__(self, tools=READY_TOOLS, paths=READY_PATHS, image=True, venv=True, running=(), projects=PROJECTS,  # pragma: allowlist secret
                 token=TOKEN_OK, bridge_nf="0", egress=True, chains=("DOCKER-CT", "DOCKER-FORWARD"), rules=(), answers=(), fixable=True):  # pragma: allowlist secret
        self.tools = set(tools)
        self.paths = set(paths)
        self.image = image
        self.venv = venv
        self.running = list(running)
        self.projects = projects
        self.token = token
        self.bridge_nf = bridge_nf
        self.egress = egress
        self.chains = set(chains)
        self.rules = set(rules)
        self.answers = list(answers)
        self.fixable = fixable
        self.calls: list[list[str]] = []
        self.envs: list[dict] = []
        self.posts: list[tuple[str, dict]] = []

    def run(self, args, *, cwd=None, env=None, timeout=None):
        self.calls.append([str(a) for a in args])
        self.envs.append(dict(env or {}))
        text = " ".join(str(a) for a in args)
        bare = [str(a) for a in args[1:]] if args[:1] == ["sudo"] else [str(a) for a in args]
        if bare[:2] == ["sysctl", "-n"]:
            return 0, self.bridge_nf
        if bare[:2] == ["sysctl", "-w"]:
            self.bridge_nf = "0"
            return 0, ""
        if bare[:1] in (["iptables-legacy"], ["iptables"]):
            if bare[1:3] == ["-n", "-L"]:
                return (0 if bare[3] in self.chains else 1), ""
            rule = " ".join(bare[2:])
            if bare[1] == "-C":
                return (0 if rule in self.rules else 1), ""
            if bare[1] == "-I":
                self.rules.add(rule)
                self.egress = self.egress or (self.fixable and len(self.rules) >= len(lb.BRIDGE_RULES))
                return 0, ""
        if args[:2] == ["docker", "exec"] and "create_connection" in text:
            return (0 if self.egress else 1), ""
        if args[:3] == ["docker", "image", "inspect"]:
            return (0 if self.image else 1), ""
        if "import pyodbc" in text:
            return (0 if self.venv else 1), ""
        if "grep -rhoE" in text:
            return 0, AZURITE_KEY + "\n"
        if args[:2] == ["docker", "ps"]:
            return 0, "\n".join(self.running)
        if args[:2] == ["docker", "inspect"]:
            return 0, "healthy"
        if args[:2] == ["docker", "build"]:
            self.image = True  # pragma: allowlist secret
        return 0, ""

    def which(self, name):
        return f"/usr/bin/{name}" if name in self.tools else None

    def exists(self, path):
        return path in self.paths or path.startswith("/usr/bin/") and Path(path).name in self.tools

    def sleep(self, seconds):
        pass

    def get(self, url, timeout):
        return self.answers.pop(0) if self.answers else (200, self.projects)

    def post(self, url, form, timeout):
        self.posts.append((url, dict(form)))
        return self.token

    def commands(self) -> list[str]:
        return [" ".join(c) for c in self.calls]


@pytest.fixture
def xpf(tmp_path: Path) -> Path:
    repo = tmp_path / "xperiflow"
    (repo / ".venv" / "bin").mkdir(parents=True)  # pragma: allowlist secret
    (repo / ".venv" / "bin" / "python").write_text("")
    (repo / "container.env.example").write_text(EXAMPLE)
    return repo


def boot(shell, xpf: Path, env=SECRETS, dry=False):  # pragma: allowlist secret
    return lb.LinuxBootstrap(shell, env, xpf, xpf.parent / "home", dry_run=dry)


def run_main(shell, xpf: Path, *args: str, env=SECRETS) -> int:
    return lb.main([args[0], "--xperiflow", str(xpf), *args[1:]], shell=shell, env=env)


def test_a_clean_machine_without_a_feed_token_fails_once_naming_every_token_that_would_do(xpf, capsys):
    shell = FakeShell(tools=set(), paths=set(), image=False, venv=False)  # pragma: allowlist secret
    assert run_main(shell, xpf, "prepare", env={}) == 1
    out = capsys.readouterr().out
    [fail] = [l for l in out.splitlines() if l.startswith("FAIL")]
    assert "secrets" in fail and all(name in fail for name in ("UV_PUBLISH_TOKEN", "AZURE_DEV_OPS_PAT", "XPF_PACKAGE_PAT"))
    assert "SITE_NAME" not in fail
    assert "team or environment secret" in fail and "Cursor Settings > Cloud Agents > Secrets" in fail and "Teams get no personal secrets" in fail
    assert not any(c.startswith(("sudo", "bash", "docker compose")) for c in shell.commands())
    assert not (xpf / "container.env").exists()


def test_the_feed_token_is_needed_only_while_the_venv_or_image_is_missing(xpf):
    assert boot(FakeShell(), xpf, {}).missing_secrets() == []
    assert boot(FakeShell(image=False), xpf, {}).missing_secrets() == [lb.FEED_SECRET]  # pragma: allowlist secret


def test_a_teams_run_with_only_the_team_feed_token_needs_no_other_secret(xpf, capsys):
    team = {"XPF_PACKAGE_PAT": "team-pat-value", "USER": "ubuntu"}
    shell = FakeShell(image=False, venv=False)  # pragma: allowlist secret
    assert run_main(shell, xpf, "prepare", env=team) == 0
    assert run_main(shell, xpf, "engine", "--project-ids", "13", env=team) == 0
    out = capsys.readouterr().out
    assert "feed token from XPF_PACKAGE_PAT" in out and "team-pat-value" not in out
    uv = [e for c, e in zip(shell.calls, shell.envs) if c[1:2] == ["sync"]]
    assert uv and all(e["UV_INDEX_ONESTREAM_PASSWORD"] == "team-pat-value" for e in uv)
    [build] = [e for c, e in zip(shell.calls, shell.envs) if c[:2] == ["docker", "build"]]
    assert build["UV_PUBLISH_TOKEN"] == "team-pat-value"
    site = lb.env_values((xpf / "container.env").read_text())["SITE_NAME"]
    assert site == "ais-local-ubuntu.onestreamtest.com-AIS1-cloud" and f"SITE_NAME {site} from container.env.example's template" in out


def test_the_personal_feed_token_wins_over_the_team_one(xpf):
    env = {"XPF_PACKAGE_PAT": "team", "AZURE_DEV_OPS_PAT": "ado", "UV_PUBLISH_TOKEN": "uv"}
    assert boot(FakeShell(), xpf, env).feed_token() == ("UV_PUBLISH_TOKEN", "uv")
    assert boot(FakeShell(), xpf, {k: env[k] for k in ("XPF_PACKAGE_PAT", "AZURE_DEV_OPS_PAT")}).feed_token() == ("AZURE_DEV_OPS_PAT", "ado")


def test_a_venv_without_the_onestream_feed_packages_is_not_ready(xpf):
    shell = FakeShell()
    boot(shell, xpf)._venv_ready()
    [probe] = [c for c in shell.calls if "import pyodbc" in " ".join(c)]
    assert "environment.cloud_sync.storage_copy" in probe[-1]


def test_a_container_env_kyber_did_not_write_is_kept_and_needs_no_site_name(xpf, capsys):
    (xpf / "container.env").write_text("SITE_NAME='mine'\nFRAMEWORK_DATABASE_RESOURCE=sql-server,1433\n")
    b = boot(FakeShell(), xpf, {})
    assert b.missing_secrets() == []
    b.env_files()
    assert (xpf / "container.env").read_text().startswith("SITE_NAME='mine'")
    assert "localhost,14330" in (xpf / ".env").read_text()


def test_container_env_is_written_from_the_example_and_never_printed(xpf, capsys):
    b = boot(FakeShell(), xpf)
    b.env_files()
    out = capsys.readouterr().out
    text = (xpf / "container.env").read_text()
    values = lb.env_values(text)
    assert text.startswith(lb.MARKER)
    assert values["SITE_NAME"] == "ais-local-ben.onestreamtest.com-AIS1-cloud"
    assert values["MSSQL_SA_PASSWORD"] == values["SQL_PASSWORD"] != "replace-with-local-password"
    assert values["AZURE_CLIENT_ID"] == "client-id-value" and values["APIM_DC_PRIMARY_KEY"] == ""
    assert values["AZURE_STORAGE_ACCOUNT_NAME"] == "devstoreaccount1"
    assert "BlobEndpoint=http://azurite:10000/devstoreaccount1" in values["AZURE_STORAGE_CONNECTION_STRING"]
    assert "{{" not in text
    host = lb.env_values((xpf / ".env").read_text())
    assert host["FRAMEWORK_DATABASE_RESOURCE"] == host["DATASOURCES_DATABASE_RESOURCE"] == "localhost,14330"
    assert host["MSSQL_HOST"] == "localhost" and "http://127.0.0.1:10000/devstoreaccount1" in host["AZURE_STORAGE_CONNECTION_STRING"]
    assert "left empty, not set on this agent: APIM_DC_PRIMARY_KEY" in out
    for secret in (values["MSSQL_SA_PASSWORD"], AZURITE_KEY, "client-id-value"):
        assert secret not in out


def test_a_rewrite_keeps_the_sql_password_the_running_server_was_created_with(xpf):
    boot(FakeShell(), xpf).env_files()
    first = lb.env_values((xpf / "container.env").read_text())["MSSQL_SA_PASSWORD"]
    boot(FakeShell(), xpf).env_files()
    assert lb.env_values((xpf / "container.env").read_text())["MSSQL_SA_PASSWORD"] == first


def test_a_ready_machine_installs_nothing_and_stops_the_engine_before_starting_sql(xpf, capsys):
    shell = FakeShell(running=["xperiflow-fastapi", "xperiflow-proxy", "other"])
    assert run_main(shell, xpf, "prepare") == 0
    cmds = shell.commands()
    assert not any("apt-get" in c or "get.docker.com" in c or "uv sync" in c for c in cmds)
    stop = next(i for i, c in enumerate(cmds) if c.startswith("docker stop"))
    up = next(i for i, c in enumerate(cmds) if "compose" in c and " up -d " in c)
    assert stop < up and cmds[stop] == "docker stop xperiflow-proxy xperiflow-fastapi"
    assert cmds[up].endswith("up -d sql-server azurite") and str(lb.OVERRIDE) in cmds[up]


def test_missing_tools_are_installed_with_the_microsoft_packages(xpf, monkeypatch):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(tools={"docker", "sudo", "curl"}, paths=set())
    boot(shell, xpf).tools()
    cmds = shell.commands()
    apt = next(c for c in cmds if "apt-get install" in c)
    assert apt.startswith("sudo bash -c") and all(p in apt for p in ("msodbcsql18", "mssql-tools18", "powershell", "unzip", "ACCEPT_EULA=Y"))
    assert any("aka.ms/sqlpackage-linux" in c for c in cmds) and any("downloadazcopy-v10-linux" in c for c in cmds)
    assert any("InstallAzureCLIDeb" in c for c in cmds) and any("astral.sh/uv" in c for c in cmds)


def test_without_sudo_the_install_fails_naming_what_needs_root(xpf, monkeypatch):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(tools={"docker", "curl"}, paths=set())
    with pytest.raises(lb.StepFailed, match="apt install needs root"):
        boot(shell, xpf).tools()


def test_a_missing_venv_is_built_with_uv_and_the_feed_token(xpf):
    shell = FakeShell(venv=False)  # pragma: allowlist secret
    boot(shell, xpf).venv()
    syncs = [c for c in shell.calls if c[1:2] == ["sync"] or c[1:3] == ["pip", "install"]]
    assert len(syncs) == 4 and syncs[0][:5] == ["/usr/bin/uv", "sync", "--locked", "--no-install-project", "--group"]


def test_the_engine_is_built_when_missing_started_and_must_list_the_projects(xpf, capsys):
    shell = FakeShell(image=False)  # pragma: allowlist secret
    assert run_main(shell, xpf, "engine", "--project-ids", "13,14") == 0
    cmds = shell.commands()
    assert any(c.startswith("docker build -t xperiflow:latest") and "id=uv_publish_token,env=UV_PUBLISH_TOKEN" in c for c in cmds)
    assert any(c.endswith("up -d fastapi dash proxy") for c in cmds)
    assert "lists [13, 14]" in capsys.readouterr().out


def test_an_engine_that_does_not_list_a_pulled_project_fails(xpf, capsys):
    assert run_main(FakeShell(), xpf, "engine", "--project-ids", "15") == 1
    assert "does not list [15]" in capsys.readouterr().out


def test_a_dry_run_changes_nothing(xpf, capsys):
    shell = FakeShell(tools={"docker"}, paths=set(), venv=False, running=["xperiflow-fastapi"])  # pragma: allowlist secret
    assert run_main(shell, xpf, "prepare", "--dry-run") == 0
    assert not (xpf / "container.env").exists() and not (xpf / ".env").exists()
    assert all(c.startswith(("docker info", "docker image inspect", "docker ps", "sysctl -n")) or "import pyodbc" in c for c in shell.commands())
    out = capsys.readouterr().out
    assert "would install" in out and "would stop xperiflow-fastapi" in out


def test_a_daemon_started_in_the_background_does_not_hold_the_callers_output_open(tmp_path):
    import subprocess
    import time

    script = f"false || pgrep -x no-such-daemon-here >/dev/null || {lb.detached('sleep 30', str(tmp_path / 'log'))}"  # pragma: allowlist secret
    started = time.monotonic()
    proc = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=20)  # pragma: allowlist secret
    assert proc.returncode == 0 and time.monotonic() - started < 5
    subprocess.run(["pkill", "-f", "^sleep 30$"], check=False)  # pragma: allowlist secret


def test_a_stale_client_secret_stops_prepare_before_anything_moves_and_is_not_retried(xpf, capsys):
    shell = FakeShell(tools=set(), paths=set(), image=False, venv=False, token=refused(7000215))  # pragma: allowlist secret
    assert run_main(shell, xpf, "prepare", env={**SECRETS, **SP}) == 1
    out = capsys.readouterr().out
    [fail] = [l for l in out.splitlines() if l.startswith("FAIL")]
    assert fail.split()[1] == "secrets" and "AADSTS7000215" in fail and "stale" in fail
    assert "Update the team AZURE_CLIENT_SECRET" in fail and "Not retried" in fail
    assert len(shell.posts) == 1 and SP_SECRET not in out
    assert not any(c.startswith(("sudo", "bash", "docker")) for c in shell.commands())
    assert not (xpf / "container.env").exists()


def test_an_expired_client_secret_is_named_the_same_way(xpf, capsys):
    assert run_main(FakeShell(token=refused(7000222, status=400)), xpf, "secrets", env={**SECRETS, **SP}) == 1
    out = capsys.readouterr().out
    assert "AADSTS7000222 (expired client secret)" in out and "Update the team AZURE_CLIENT_SECRET" in out


def test_another_refusal_names_all_three_service_principal_secrets(xpf, capsys):
    assert run_main(FakeShell(token=refused(700016, error="unauthorized_client", status=400)), xpf, "secrets", env={**SECRETS, **SP}) == 1
    [fail] = [l for l in capsys.readouterr().out.splitlines() if l.startswith("FAIL")]
    assert "AADSTS700016" in fail and all(k in fail for k in lb.SP_KEYS) and "stale" not in fail


def test_a_working_service_principal_gets_one_token_and_nothing_is_printed(xpf, capsys):
    shell = FakeShell()
    assert run_main(shell, xpf, "secrets", env={**SECRETS, **SP}) == 0
    out = capsys.readouterr().out
    [(url, form)] = shell.posts
    assert url == "https://login.microsoftonline.com/tenant-value/oauth2/v2.0/token"
    assert form["grant_type"] == "client_credentials" and form["client_id"] == "client-id-value" and form["client_secret"] == SP_SECRET  # pragma: allowlist secret
    assert "gets a token" in out and SP_SECRET not in out and "token-value" not in out


def test_an_unreachable_login_endpoint_warns_and_prepare_goes_on(xpf, capsys):
    assert run_main(FakeShell(token=(0, "timed out")), xpf, "prepare", env={**SECRETS, **SP}) == 0
    assert "WARN  secrets" in capsys.readouterr().out


def test_without_the_service_principal_secrets_no_token_is_requested(xpf, capsys):
    shell = FakeShell()
    assert run_main(shell, xpf, "secrets", env={**SECRETS, "AZURE_CLIENT_ID": "id"}) == 0
    assert not shell.posts and "AZURE_TENANT_ID, AZURE_CLIENT_SECRET not set" in capsys.readouterr().out


def test_prepare_turns_off_bridged_iptables_so_appnet_reaches_sql_server(xpf, monkeypatch, capsys):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(bridge_nf="1")
    assert run_main(shell, xpf, "prepare") == 0
    assert f"sudo sysctl -w {lb.BRIDGE_NF}=0" in shell.commands()
    assert "it was 1" in capsys.readouterr().out
    again = FakeShell()
    assert run_main(again, xpf, "prepare") == 0
    assert not any("sysctl -w" in c for c in again.commands())


def test_blocked_egress_opens_the_bridge_and_restarts_fastapi_before_the_project_check(xpf, monkeypatch, capsys):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(tools=READY_TOOLS | {"iptables-legacy"}, egress=False)  # pragma: allowlist secret
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 0
    cmds = shell.commands()
    inserts = [c for c in cmds if " -I " in c]
    assert inserts == [
        "sudo iptables-legacy -I DOCKER-CT -o br-+ -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT",
        "sudo iptables-legacy -I DOCKER-FORWARD -i br-+ -j ACCEPT",
    ]
    up = next(i for i, c in enumerate(cmds) if c.endswith("up -d fastapi dash proxy"))
    restart = cmds.index("docker restart xperiflow-fastapi")
    assert up < cmds.index(inserts[0]) < restart
    out = capsys.readouterr().out
    assert "OK    egress" in out and "restarted xperiflow-fastapi" in out and "lists [13]" in out


def test_the_bridge_rules_are_added_once(xpf, monkeypatch):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    present = {" ".join([chain, *rule]) for chain, rule in lb.BRIDGE_RULES}
    shell = FakeShell(tools=READY_TOOLS | {"iptables-legacy"}, egress=False, rules=present)  # pragma: allowlist secret
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 0
    assert not any(" -I " in c for c in shell.commands()) and "docker restart xperiflow-fastapi" not in shell.commands()


def test_without_dockers_newer_chains_the_rules_go_in_forward(xpf, monkeypatch):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(egress=False, chains=())  # pragma: allowlist secret
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 0
    assert [c for c in shell.commands() if " -I " in c] == [
        "sudo iptables -I FORWARD -o br-+ -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT",
        "sudo iptables -I FORWARD -i br-+ -j ACCEPT",
    ]


def test_egress_still_blocked_after_the_rules_warns_and_the_project_check_decides(xpf, monkeypatch, capsys):
    monkeypatch.setattr(lb.os, "geteuid", lambda: 1000)
    shell = FakeShell(egress=False, fixable=False)  # pragma: allowlist secret
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 0
    out = capsys.readouterr().out
    assert "WARN  egress" in out and "still can't reach" in out and "lists [13]" in out
    assert "docker restart xperiflow-fastapi" not in shell.commands()


def test_the_engine_is_up_only_when_the_proxy_answers_with_the_projects(xpf, capsys):
    shell = FakeShell(answers=[(0, "connection refused"), (502, "Bad Gateway"), (200, json.dumps({"data": {"datatable": {"data": []}}}))])
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 0
    assert not shell.answers and "lists [13]" in capsys.readouterr().out


def test_an_engine_that_never_answers_fails_with_fastapis_health(xpf, capsys):
    shell = FakeShell(answers=[(502, "Bad Gateway")] * 200)
    assert run_main(shell, xpf, "engine", "--project-ids", "13") == 1
    [fail] = [l for l in capsys.readouterr().out.splitlines() if l.startswith("FAIL")]
    assert "answered 502" in fail and "xperiflow-fastapi health: healthy" in fail
