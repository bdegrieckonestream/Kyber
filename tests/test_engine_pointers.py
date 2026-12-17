"""Tests for skills/xpf-cloud-pull/scripts/engine_pointers.py: which pointers move to the engine's SQL server, through a
fake store, and when the script changes nothing, so no test needs SQL Server or pyodbc."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull" / "scripts" / "engine_pointers.py"
spec = importlib.util.spec_from_file_location("engine_pointers", SCRIPT)
ep = importlib.util.module_from_spec(spec)
sys.modules["engine_pointers"] = ep
spec.loader.exec_module(ep)

HOST = ep.Target("localhost,14330", "localhost,14330")
ENGINE = ep.Target("sql-server,1433", "sql-server,1433")


class FakeStore(ep.IPointerStore):
    def __init__(self, rows: dict[int, str]) -> None:
        self.rows = dict(rows)
        self.log: list[tuple] = []

    def project_resources(self, project_ids):
        return {pid: self.rows[pid] for pid in project_ids if pid in self.rows}

    def set_project_resource(self, project_ids, resource):
        self.log.append(("set", tuple(project_ids), resource))
        for pid in project_ids:
            self.rows[pid] = resource

    def replace_in_connections(self, project_db, old, new):
        self.log.append(("replace", project_db, old, new))


def test_each_pulled_project_and_its_sql_inputs_move_to_the_engine_s_server(capsys):
    store = FakeStore({13: "localhost,14330", 14: "sql-ds-aistage-ais1"})
    ep.EnginePointers(store).run([13, 14], HOST, ENGINE)
    assert store.rows == {13: "sql-server,1433", 14: "sql-server,1433"}
    assert store.log == [
        ("set", (13, 14), "sql-server,1433"),
        ("replace", "FOR_13", "localhost,14330", "sql-server,1433"),
        ("replace", "FOR_14", "localhost,14330", "sql-server,1433"),
    ]
    out = capsys.readouterr().out
    assert "project 13: localhost,14330 -> sql-server,1433" in out and "project 14: sql-ds-aistage-ais1 -> sql-server,1433" in out


def test_a_project_without_a_framework_row_is_reported_and_left_alone(capsys):
    store = FakeStore({13: "localhost,14330"})
    ep.EnginePointers(store).run([13, 99], HOST, ENGINE)
    assert store.log[0] == ("set", (13,), "sql-server,1433") and ("replace", "FOR_99", "localhost,14330", "sql-server,1433") not in store.log
    assert "no framework Project row for [99]" in capsys.readouterr().out


def test_only_the_pointer_that_differs_moves():
    store = FakeStore({13: "localhost,14330"})
    ep.EnginePointers(store).run([13], HOST, ep.Target("sql-server,1433", "localhost,14330"))
    assert store.log == [("set", (13,), "sql-server,1433")]


@pytest.mark.parametrize("text,expected", [
    ("FRAMEWORK_DATABASE_RESOURCE='sql-server,1433'\nDATASOURCES_DATABASE_RESOURCE=\"ds,1433\"\n", ep.Target("sql-server,1433", "ds,1433")),
    ("# FRAMEWORK_DATABASE_RESOURCE=x\nFRAMEWORK_DATABASE_RESOURCE=sql-server,1433\n", ep.Target("sql-server,1433", "sql-server,1433")),
    ("SQL_USER=sa\n", None),
])
def test_the_engine_target_comes_from_its_env_file(tmp_path, text, expected):
    path = tmp_path / "container.env"
    path.write_text(text)
    assert ep.engine_target(ep.env_values(path)) == expected


def test_without_the_engine_s_env_file_nothing_is_imported_or_changed(tmp_path, capsys):
    assert ep.main(["--xperiflow", str(tmp_path), "--source-env", "aistage-ais1", "--project-ids", "13"]) == 0
    assert "no container.env; the projects keep .env's SQL server" in capsys.readouterr().out
