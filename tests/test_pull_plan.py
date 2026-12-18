"""Tests for skills/xpf-cloud-pull/scripts/pull_plan.py: resolving project names, skipping projects the local stack
already holds from the same environment, the project set the pull must keep, and the stack record, through fake ports,
so no test needs SQL Server, pyodbc or Azure."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "skills" / "xpf-cloud-pull" / "scripts" / "pull_plan.py"
spec = importlib.util.spec_from_file_location("pull_plan", SCRIPT)
pp = importlib.util.module_from_spec(spec)
sys.modules["pull_plan"] = pp
spec.loader.exec_module(pp)

ENV = "aistage-ais1"


class FakeCloud(pp.ICloudProjects):
    def __init__(self, names: dict[str, list[int]]) -> None:
        self.names = names
        self.lookups: list[str] = []

    def ids_named(self, name):
        self.lookups.append(name)
        return self.names.get(name, [])


class FakeLocal(pp.ILocalStack):
    def __init__(self, rows: set[int], dbs: set[str]) -> None:
        self.rows = rows
        self.dbs = dbs

    def project_ids(self):
        return set(self.rows)

    def databases(self):
        return set(self.dbs)


class FakeRecord(pp.IStackRecord):
    def __init__(self, found: tuple[str, list[int]] | None = None) -> None:
        self.found = found
        self.saved: list[tuple[str, list[int]]] = []

    def load(self):
        return self.found

    def save(self, source_env, project_ids):
        self.saved.append((source_env, list(project_ids)))


def unused(what: str):
    def fail():
        raise AssertionError(f"{what} was connected to, but nothing needed it")

    return fail


def planner(record: FakeRecord, cloud: FakeCloud | None = None, local: FakeLocal | None = None) -> pp.PullPlanner:
    return pp.PullPlanner(ENV, (lambda: cloud) if cloud else unused("the cloud"), (lambda: local) if local else unused("the local SQL Server"), record)


def held_stack(*ids: int) -> FakeLocal:
    return FakeLocal(set(ids), {"master", "Xperiflow", *(f"FOR_{i}" for i in ids)})


def test_a_first_pull_of_several_ids_imports_and_keeps_them_all_without_any_connection():
    plan = planner(FakeRecord()).plan(["13", "14", "13"], local=True, force=False, resume=False)  # pragma: allowlist secret
    assert plan == pp.Plan(requested=[13, 14], keep=[13, 14], new=[13, 14], to_import=[13, 14], pull=True)  # pragma: allowlist secret


def test_names_resolve_to_ids_in_the_cloud_framework(capsys):
    cloud = FakeCloud({"PD_SAGE_FOR_proj_20261214_pb2t": [13], "Golfstream": [21]})
    plan = planner(FakeRecord(), cloud).plan(["PD_SAGE_FOR_proj_20261214_pb2t", "21", "Golfstream"], local=False, force=False, resume=False)  # pragma: allowlist secret
    assert plan.requested == [13, 21] and plan.keep == [13, 21]
    assert cloud.lookups == ["PD_SAGE_FOR_proj_20261214_pb2t", "Golfstream"]
    assert "PD_SAGE_FOR_proj_20261214_pb2t -> 13" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("names", "message"),
    [({}, "no project named 'Nope' in aistage-ais1's cloud framework; pass its ID"), ({"Nope": [7, 3]}, "2 projects in aistage-ais1 are named 'Nope' (IDs 3, 7); pass the ID")],
)
def test_an_unknown_or_ambiguous_name_fails_and_names_the_fix(names, message):
    with pytest.raises(pp.StepFailed, match=message.replace("(", r"\(").replace(")", r"\)")):
        planner(FakeRecord(), FakeCloud(names)).plan(["Nope"], local=False, force=False, resume=False)  # pragma: allowlist secret


def test_every_project_already_in_the_stack_skips_the_import_and_the_pull(capsys):
    plan = planner(FakeRecord((ENV, [13, 14])), local=held_stack(13, 14)).plan(["14", "13"], local=True, force=False, resume=False)  # pragma: allowlist secret
    assert plan == pp.Plan(requested=[14, 13], keep=[14, 13], new=[], to_import=[], pull=False)  # pragma: allowlist secret
    out = capsys.readouterr().out
    assert "already in the local stack from aistage-ais1: [14, 13]" in out and "nothing to import or pull" in out


def test_a_project_added_to_the_stack_is_imported_alone_and_the_pull_keeps_the_others(capsys):
    plan = planner(FakeRecord((ENV, [13, 14])), local=held_stack(13, 14)).plan(["13", "21"], local=True, force=False, resume=False)  # pragma: allowlist secret
    assert plan.new == [21] and plan.to_import == [21] and plan.pull
    assert plan.keep == [13, 21, 14]
    assert "import [21] beside [13, 14]; the framework is imported again and the pull keeps [13, 21, 14]" in capsys.readouterr().out


def test_a_stack_from_another_environment_keeps_nothing(capsys):
    plan = planner(FakeRecord(("aisqa2-ais2", [13]))).plan(["13"], local=True, force=False, resume=False)  # pragma: allowlist secret
    assert plan.new == [13] and plan.keep == [13]
    assert "holds aisqa2-ais2's framework and projects [13]" in capsys.readouterr().out


def test_a_recorded_project_the_sql_server_lost_is_pulled_again(capsys):
    local = FakeLocal({13, 14}, {"Xperiflow", "for_13"})
    plan = planner(FakeRecord((ENV, [13, 14])), local=local).plan(["13", "14"], local=True, force=False, resume=False)  # pragma: allowlist secret
    assert plan.new == [14] and plan.keep == [13, 14]
    assert "lists [14], but the local SQL Server has no Project row or FOR_<id> database" in capsys.readouterr().out


def test_force_imports_every_requested_project_again():
    plan = planner(FakeRecord((ENV, [13])), local=held_stack(13)).plan(["13"], local=True, force=True, resume=False)  # pragma: allowlist secret
    assert plan.to_import == [13] and plan.pull


def test_resume_imports_nothing_and_still_pulls_every_kept_project():
    plan = planner(FakeRecord((ENV, [13])), local=held_stack(13)).plan(["14"], local=True, force=False, resume=True)  # pragma: allowlist secret
    assert plan.to_import == [] and plan.pull and plan.keep == [14, 13]


def test_without_kyber_s_import_the_stack_is_not_read():
    plan = planner(FakeRecord((ENV, [13]))).plan(["13"], local=False, force=False, resume=False)  # pragma: allowlist secret
    assert plan.to_import == [13] and plan.keep == [13]


def test_an_empty_project_list_fails():
    with pytest.raises(pp.StepFailed, match="at least one project"):
        planner(FakeRecord()).plan(pp.parse_refs(" , ,"), local=True, force=False, resume=False)  # pragma: allowlist secret


def test_the_cli_records_the_stack_and_the_next_plan_reads_it(tmp_path, capsys):
    assert pp.main(["record", "--xperiflow", str(tmp_path), "--source-env", ENV, "--projects", "13,21"]) == 0
    data = json.loads((tmp_path / pp.RECORD).read_text())
    assert data["sourceEnv"] == ENV and data["projectIds"] == [13, 21] and data["updated"]
    assert pp.JsonStackRecord(tmp_path / pp.RECORD).load() == (ENV, [13, 21])


def test_the_cli_plan_prints_its_json_last_and_connects_to_nothing_for_ids(tmp_path, capsys):
    assert pp.main(["plan", "--xperiflow", str(tmp_path), "--source-env", ENV, "--projects", "13, 14", "--local"]) == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert json.loads(last) == {"requested": [13, 14], "keep": [13, 14], "new": [13, 14], "import": [13, 14], "pull": True}  # pragma: allowlist secret


def test_an_unreadable_record_warns_and_pulls_everything(tmp_path, capsys):
    path = tmp_path / pp.RECORD
    path.parent.mkdir(parents=True)  # pragma: allowlist secret
    path.write_text("not json")
    assert pp.JsonStackRecord(path).load() is None
    assert "not a stack record Kyber can read" in capsys.readouterr().out


def test_a_cloud_lookup_refused_by_the_firewall_says_to_pass_ids():
    class Refused(Exception):
        pass

    class Odbc:
        Error = Refused

        def connect(self, *_a, **_k):
            raise Refused("Cannot open server requested by the login. Client with IP address '3.41.214.9' is not allowed (40615)")

    cloud = pp.PyodbcCloudProjects(Odbc(), "sql-ds-aistage-ais1.database.windows.net", "fw", "u", "pw-never-shown")
    with pytest.raises(pp.StepFailed) as err:
        cloud.ids_named("Golfstream")
    assert "refuses this machine's IP 3.41.214.9 (40615); pass project IDs instead of names" in str(err.value)
    assert "pw-never-shown" not in str(err.value)
