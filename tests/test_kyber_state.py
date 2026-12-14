"""Tests for skills/kyber-help/scripts/kyber_state.py, run against throwaway git repos."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "skills" / "kyber-help" / "scripts" / "kyber_state.py"
spec = importlib.util.spec_from_file_location("kyber_state", SCRIPT)
ks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ks)

SESSION = "docs/worklog/2026-12-14-csv-export"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ticket(key: str, ready: str = "yes", blocked_by: list[str] | None = None, reason: str | None = None) -> dict:
    return {"slice": 1, "key": key, "summary": f"(XPF) {key}", "repo": "xperiflow",
            "ready_for_agent": ready, "ready_reason": reason, "blocked_by": blocked_by or []}


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("KYBER_HOME", str(tmp_path / "home"))
    root = tmp_path / "synapse"
    root.mkdir()
    git(root, "init", "-q", "-b", "dev")
    git(root, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
    return root


def test_empty_repo_is_at_idea(repo: Path) -> None:
    state = ks.collect(repo, set())
    assert state["stage"] == "idea"
    assert state["sessions"] == []
    assert state["git"]["branch"] == "dev"
    assert state["open_runs"] == []


@pytest.mark.parametrize(
    ("files", "stage"),
    [
        (["brainstorming/0001-grill-csv-export.md"], "spec"),
        (["brainstorming/0001-grill-csv-export.md", "designs/0001-spec-csv-export.md"], "tickets"),
        (["designs/0001-design-csv-export.md", "designs/0001-impl-csv-export.md"], "tickets"),
    ],
)
def test_stage_follows_the_newest_session(repo: Path, files: list[str], stage: str) -> None:
    for name in files:
        write(repo / SESSION / name, "# x\n")
    state = ks.collect(repo, set())
    assert state["stage"] == stage
    assert state["sessions"][0]["path"] == SESSION


def test_newest_session_wins_and_empty_sessions_are_ignored(repo: Path) -> None:
    write(repo / "docs/worklog/2026-11-01-old/designs/0001-spec-old.md", "# x\n")
    write(repo / "docs/worklog/2026-12-01-new/brainstorming/0001-grill-new.md", "# x\n")
    (repo / "docs/worklog/2026-12-20-empty").mkdir(parents=True)
    state = ks.collect(repo, set())
    assert [s["path"] for s in state["sessions"]] == ["docs/worklog/2026-12-01-new", "docs/worklog/2026-11-01-old"]
    assert state["stage"] == "spec"


def test_monorepo_package_worklogs_are_found(repo: Path) -> None:
    write(repo / "packages/caching/docs/worklog/2026-12-02-locks/designs/0001-spec-locks.md", "# x\n")
    assert ks.collect(repo, set())["sessions"][0]["path"] == "packages/caching/docs/worklog/2026-12-02-locks"


def test_ticket_graph_splits_frontier_skipped_and_blocked(repo: Path) -> None:
    graph = {"tickets": [
        ticket("AIENG-1"),
        ticket("AIENG-2", blocked_by=["AIENG-1"]),
        ticket("AIENG-3", ready="no", reason="needs a design decision"),
        ticket("AIENG-4", blocked_by=["AIENG-99"]),
    ]}
    write(repo / SESSION / "designs/0001-spec-csv-export.md", "# x\n")
    write(repo / SESSION / "designs/0001-tickets.json", json.dumps(graph))
    state = ks.collect(repo, set())
    g = state["graph"]
    assert state["stage"] == "build"
    assert [t["key"] for t in g["frontier"]] == ["AIENG-1"]
    assert g["skipped"] == [{"key": "AIENG-3", "summary": "(XPF) AIENG-3", "reason": "needs a design decision"}]
    assert {t["key"]: t["by"] for t in g["blocked"]} == {"AIENG-2": ["AIENG-1"], "AIENG-4": ["AIENG-99"]}

    g = ks.collect(repo, {"AIENG-1", "AIENG-99"})["graph"]
    assert [t["key"] for t in g["frontier"]] == ["AIENG-2", "AIENG-4"]
    assert g["done"] == ["AIENG-1"]


def test_all_done_is_review_and_nothing_startable_is_blocked() -> None:
    graph = {"tickets": [ticket("A-1"), ticket("A-2", blocked_by=["A-1"])]}
    assert ks.stage({"specs": ["x"]}, ks.frontier(graph, {"A-1", "A-2"})) == "review"
    stuck = {"tickets": [ticket("A-1", ready="no"), ticket("A-2", blocked_by=["A-1"])]}
    assert ks.stage({"specs": ["x"]}, ks.frontier(stuck, set())) == "blocked"


def test_missing_ready_line_is_skipped_when_the_graph_tracks_readiness() -> None:
    t = ticket("A-2")
    del t["ready_for_agent"]
    assert ks.frontier({"tickets": [ticket("A-1"), t]}, set())["skipped"][0]["reason"] == "no Ready for agent line"


def test_graph_without_readiness_treats_every_ticket_as_ready() -> None:
    graph = {"tickets": [{"key": "#12", "blocked_by": []}, {"key": "#13", "blocked_by": ["#12"]}]}
    result = ks.frontier(graph, set())
    assert [t["key"] for t in result["frontier"]] == ["#12"]
    assert result["skipped"] == []


def test_base_docs_specs_folder_is_read(repo: Path) -> None:
    write(repo / "docs/specs/README.md", "# specs\n")
    write(repo / "docs/specs/csv-export.md", "# spec\n")
    state = ks.collect(repo, set())
    assert state["sessions"][0]["path"] == "docs/specs"
    assert state["sessions"][0]["specs"] == ["csv-export.md"]
    assert state["stage"] == "tickets"
    write(repo / "docs/specs/csv-export-tickets.json", json.dumps({"tickets": [{"key": "#1", "blocked_by": []}]}))
    state = ks.collect(repo, set())
    assert state["graph"]["file"] == "docs/specs/csv-export-tickets.json"
    assert state["stage"] == "build"


def test_docs_folder_from_a_docs_layout_rule(repo: Path, capsys: pytest.CaptureFixture) -> None:
    write(repo / "design/plans/importer.md", "# spec\n")
    assert ks.collect(repo, set())["stage"] == "idea"
    assert ks.collect(repo, set(), [Path("design/plans")])["sessions"][0]["path"] == "design/plans"
    assert ks.main(["--repo", str(repo), "--docs", "design/plans"]) == 0
    assert "docs: design/plans" in capsys.readouterr().out


def test_cycle_is_reported_not_broken() -> None:
    graph = {"tickets": [ticket("A-1", blocked_by=["A-2"]), ticket("A-2", blocked_by=["A-1"])]}
    result = ks.frontier(graph, set())
    assert result["cycle"] in (["A-1", "A-2", "A-1"], ["A-2", "A-1", "A-2"])
    assert result["frontier"] == []
    assert ks.stage({"specs": ["x"]}, result) == "blocked"


def test_unreadable_ticket_graph_is_reported(repo: Path) -> None:
    write(repo / SESSION / "designs/0001-tickets.json", "{not json")
    state = ks.collect(repo, set())
    assert state["graph"] is None
    assert state["tickets_error"].startswith(f"{SESSION}/designs/0001-tickets.json")


def test_open_runs_for_this_repo_only(repo: Path, tmp_path: Path) -> None:
    runs = tmp_path / "home" / "runs"
    base = {"playbook": "bug-fix", "task": "fix export", "started": "2026-12-14T10:00:00Z", "ended": None,
            "steps": [{"n": 1, "title": "Reproduce", "ended": "2026-12-14T10:05:00Z"}, {"n": 2, "title": "Fix", "ended": None}]}
    write(runs / "a.json", json.dumps({**base, "id": "20261214-100000-aaaa", "repo": "synapse"}))
    write(runs / "b.json", json.dumps({**base, "id": "20261214-100000-bbbb", "repo": "xperiflow"}))
    write(runs / "c.json", json.dumps({**base, "id": "20261214-100000-cccc", "repo": "synapse", "ended": "2026-12-14T11:00:00Z"}))
    write(runs / "broken.json", "{")
    state = ks.collect(repo, set())
    assert [r["id"] for r in state["open_runs"]] == ["20261214-100000-aaaa"]
    assert state["open_runs"][0]["open_step"] == "Fix"
    assert 'open run: 20261214-100000-aaaa bug-fix "fix export"' in ks.render(state)


def test_cli_text_json_and_not_a_repo(repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert ks.main(["--repo", str(repo)]) == 0
    assert "stage: idea" in capsys.readouterr().out
    assert ks.main(["--repo", str(repo), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["repo"] == "synapse"
    (tmp_path / "plain").mkdir()
    assert ks.main(["--repo", str(tmp_path / "plain")]) == 2
