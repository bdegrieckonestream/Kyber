"""Tests for skills/xpf-cloud-pull/scripts/linux_import.py: the Linux import's order of steps, its cloud and firewall
handling, the bacpac cache-or-export and the SQL-login stand-in for xperiflow's Trusted_Connection helpers, through fake
ports, so no test needs SQL Server, pyodbc or Azure."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull" / "scripts" / "linux_import.py"
spec = importlib.util.spec_from_file_location("linux_import", SCRIPT)
li = importlib.util.module_from_spec(spec)
sys.modules["linux_import"] = li
spec.loader.exec_module(li)

NAMES = li.Names(cloud_framework="sqldb-fw", cloud_datasources="sqldb-ds", local_framework="Xperiflow", local_datasources="XperiflowDS")


class FakeCatalog(li.ICloudCatalog):
    def __init__(self, schemas: dict[int, str], fail: list[Exception] | None = None) -> None:
        self.schemas = schemas
        self.fail = list(fail or [])
        self.calls = 0

    def project_schemas(self, project_ids):
        self.calls += 1
        if self.fail:
            raise self.fail.pop(0)
        return {pid: self.schemas[pid] for pid in project_ids}


class FakeSource(li.IBacpacSource):
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def acquire(self, cloud_db, target, force_export):
        self.log.append(f"acquire {cloud_db}")
        target.write_bytes(b"x" * 10)
        return "exported"


class FakeServer(li.ILocalServer):
    def __init__(self, log: list[str], existing: set[str] = frozenset(), fail_import: str = "") -> None:
        self.log = log
        self.existing = set(existing)
        self.fail_import = fail_import

    def check_admin(self):
        self.log.append("check_admin")

    def archive_and_drop(self, db):
        self.log.append(f"archive {db}")
        return f"/var/opt/mssql/data/{db}.bak" if db in self.existing else None

    def import_bacpac(self, bacpac, db):
        if db == self.fail_import:
            raise RuntimeError("sqlpackage Import exited 1")
        self.log.append(f"import {db}")

    def settle(self, db):
        self.log.append(f"settle {db}")


def job(tmp_path, log, catalog=None, server=None):
    return li.LinuxImport(NAMES, catalog or FakeCatalog({12: "FOR_12", 15: "FOR_15"}), FakeSource(log), server or FakeServer(log), tmp_path)


def test_acquires_every_bacpac_then_archives_then_imports_and_settles_each(tmp_path, capsys):
    log: list[str] = []
    job(tmp_path, log, server=FakeServer(log, existing={"Xperiflow"})).run(li.Options(project_ids=[12, 15], import_parallelism=1))
    assert log == [
        "check_admin",
        "acquire sqldb-fw", "acquire sqldb-ds", "acquire FOR_12", "acquire FOR_15",
        "archive Xperiflow", "archive XperiflowDS", "archive FOR_12", "archive FOR_15",
        "import Xperiflow", "settle Xperiflow", "import XperiflowDS", "settle XperiflowDS",
        "import FOR_12", "settle FOR_12", "import FOR_15", "settle FOR_15",
    ]
    out = capsys.readouterr().out
    assert "[Xperiflow] backed up to /var/opt/mssql/data/Xperiflow.bak" in out and "12 -> FOR_12" in out


@pytest.mark.parametrize("opts,expected", [
    ({"skip_datasources": True}, ["sqldb-fw", "FOR_12"]),
    ({"skip_shared_dbs": True}, ["FOR_12"]),
])
def test_the_pull_s_skip_flags_shape_the_plan(tmp_path, opts, expected):
    log: list[str] = []
    job(tmp_path, log).run(li.Options(project_ids=[12], **opts))
    assert [l.split()[1] for l in log if l.startswith("acquire")] == expected


def test_a_dry_run_touches_nothing(tmp_path, capsys):
    li.LinuxImport(NAMES, None, None, None, tmp_path).run(li.Options(project_ids=[12], dry_run=True))
    out = capsys.readouterr().out
    assert out.count("OK    plan") == 3 and "FOR_12.bacpac" in out


def test_a_project_db_not_named_for_id_is_refused_before_any_bacpac(tmp_path):
    log: list[str] = []
    with pytest.raises(li.StepFailed, match="not named FOR_<id>"):
        job(tmp_path, log, catalog=FakeCatalog({12: "FOR_12_old"})).run(li.Options(project_ids=[12]))
    assert not [l for l in log if l.startswith("acquire")]


def test_a_firewall_refusal_stops_with_the_ip_and_the_runbook_and_adds_no_rule(tmp_path):
    log: list[str] = []
    catalog = FakeCatalog({12: "FOR_12"}, [li.CloudUnreachable("srv refuses this machine's IP 54.0.0.1 (40615)", firewall=True)])
    with pytest.raises(li.StepFailed) as ex:
        job(tmp_path, log, catalog=catalog).run(li.Options(project_ids=[12]))
    text = str(ex.value)
    assert "54.0.0.1" in text and "never adds a SQL firewall rule" in text and "references/azure-access-setup.md" in text
    assert catalog.calls == 1 and log == ["check_admin"]
    assert not hasattr(li, "TemporaryFirewallRule") and "firewall-rule" not in SCRIPT.read_text()


def test_an_unreachable_cloud_reuses_bacpacs_already_on_disk(tmp_path, capsys):
    for name in ("sqldb-fw", "FOR_12"):
        (tmp_path / f"{name}.bacpac").write_bytes(b"x")
    log: list[str] = []
    catalog = FakeCatalog({}, [li.CloudUnreachable("refuses (40615)", firewall=True)])
    job(tmp_path, log, catalog=catalog).run(li.Options(project_ids=[12], skip_datasources=True))
    assert "import FOR_12" in log
    assert "taken as FOR_<id>" in capsys.readouterr().out


def test_an_unreachable_cloud_without_the_bacpacs_fails(tmp_path):
    catalog = FakeCatalog({}, [li.CloudUnreachable("can't reach the server", firewall=False)])
    with pytest.raises(li.CloudUnreachable):
        job(tmp_path, [], catalog=catalog).run(li.Options(project_ids=[12]))


def test_import_failures_are_collected_and_name_each_db(tmp_path):
    log: list[str] = []
    with pytest.raises(li.StepFailed, match=r"\[FOR_12\]: sqlpackage Import exited 1"):
        job(tmp_path, log, server=FakeServer(log, fail_import="FOR_12")).run(li.Options(project_ids=[12, 15]))
    assert "settle FOR_15" in log and "settle FOR_12" not in log


def test_the_sql_login_replaces_trusted_connection_and_escapes_braces():
    seen = []
    odbc = SimpleNamespace(connect=lambda s, *a, **k: seen.append((s, k)) or "conn", Error=ValueError)
    proxy = li.SqlAuthOdbc(odbc, "sa", "p}w;d")
    conn = proxy.connect("DRIVER={x};SERVER=localhost,14330;DATABASE=master;Trusted_Connection=yes;Encrypt=no", autocommit=True)
    assert conn == "conn" and seen == [("DRIVER={x};SERVER=localhost,14330;DATABASE=master;UID={sa};PWD={p}}w;d};Encrypt=no", {"autocommit": True})]
    assert proxy.Error is ValueError


def test_module_attribute_is_restored_after_an_error():
    mod = SimpleNamespace(pyodbc="real")
    with pytest.raises(RuntimeError):
        with li.module_attribute(mod, "pyodbc", "proxy"):
            assert mod.pyodbc == "proxy"
            raise RuntimeError
    assert mod.pyodbc == "real"


def test_the_bacpac_source_reuses_then_fetches_the_cache_then_exports_and_uploads(tmp_path):
    calls = []
    cloud = SimpleNamespace(storage_account_name="sgdsx", sql_server="srv", sql_user="u", sql_password="p")

    def source(hit: bool):
        return li.XperiflowBacpacSource(
            cloud,
            Path("/sqlpackage"),
            lambda **k: calls.append(("export", k["database"])) or k["target_file"].write_bytes(b"x"),
            lambda **k: calls.append(("fetch", k["db_name"])) or hit,
            lambda **k: calls.append(("upload", k["db_name"])),
        )

    target = tmp_path / "fw.bacpac"
    assert source(True).acquire("fw", target, False) == "today's cached bacpac" and calls == [("fetch", "fw")]
    calls.clear()
    assert source(False).acquire("fw", target, False) == "exported" and calls == [("fetch", "fw"), ("export", "fw"), ("upload", "fw")]
    calls.clear()
    assert source(False).acquire("fw", target, False) == "reused the local bacpac" and calls == []
    assert source(False).acquire("fw", target, True) == "exported" and calls == [("export", "fw"), ("upload", "fw")]


def test_a_failed_sqlpackage_import_names_its_sql_error_and_hides_the_password(monkeypatch):
    out = "*** Error importing database:Could not import package.\nError SQL72014: Core Microsoft SqlClient Data Provider: Msg 2715, Cannot find data type VECTOR.\nError SQL72045: Script execution error.  The executed script:\nCREATE TABLE [dbo].[TargetEmbeddings] (\n    [ID] INT NOT NULL,\n);\n"
    monkeypatch.setattr(li.subprocess, "run", lambda cmd, **k: SimpleNamespace(returncode=1, stdout=out + "pw-secret", stderr=""))
    local = li.SqlServerLocal(None, "localhost", "sa", "pw-secret", Path("sqlpackage"), None)
    with pytest.raises(li.StepFailed) as failed:
        local.import_bacpac(Path("FOR_13.bacpac"), "FOR_13")
    assert "Cannot find data type VECTOR" in str(failed.value) and "SQL72045" in str(failed.value) and "pw-secret" not in str(failed.value)