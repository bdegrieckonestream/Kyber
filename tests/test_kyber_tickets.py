"""Tests for skills/kyber/scripts/kyber_tickets.py, which finds a prompt's tickets, groups them by the environment they
need and renders a batch's triage report, and for the fix-bug playbook's batch of tickets."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_tickets.py"
FIX_BUG = REPO_ROOT / "skills" / "kyber" / "playbooks" / "fix-bug" / "PLAYBOOK.md"
ROUTER = REPO_ROOT / "skills" / "kyber" / "SKILL.md"
spec = importlib.util.spec_from_file_location("kyber_tickets", SCRIPT)
kt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kt)

JIRA = "https://example.atlassian.net/browse"


def refs(text: str) -> list[str]:
    return [t["ref"] for t in kt.parse_tickets(text)]


def test_bare_keys_are_found_in_order_and_once():
    assert refs("Triage AIENG-1, AIENG-2, AIENG-3 and AIENG-1 again") == ["AIENG-1", "AIENG-2", "AIENG-3"]


def test_tracker_and_github_urls_are_tickets_with_their_link():
    text = (
        f"Do these tickets {JIRA}/AIENG-7 <{JIRA}/AIENG-8?focusedCommentId=1>, "
        "https://example.atlassian.net/jira/software/projects/AIENG/boards/4?selectedIssue=AIENG-9. "
        "and https://github.com/acme/widgets/issues/42."
    )
    assert kt.parse_tickets(text) == [
        {"ref": "AIENG-7", "url": f"{JIRA}/AIENG-7"},
        {"ref": "AIENG-8", "url": f"{JIRA}/AIENG-8?focusedCommentId=1"},
        {"ref": "AIENG-9", "url": "https://example.atlassian.net/jira/software/projects/AIENG/boards/4?selectedIssue=AIENG-9"},
        {"ref": "acme/widgets#42", "url": "https://github.com/acme/widgets/issues/42"},
    ]


def test_a_key_given_bare_and_as_a_link_keeps_the_link():
    assert kt.parse_tickets(f"AIENG-5 is {JIRA}/AIENG-5") == [{"ref": "AIENG-5", "url": f"{JIRA}/AIENG-5"}]


@pytest.mark.parametrize(
    "text",
    [
        "UTF-8 and SHA-256, ISO-8601, GPT-4",
        "SITE_NAME=AIENG-3 and see https://wiki.example.com/pages/AIENG-4/notes",
        "branch cursor/AIENG-5-fix, file foo.AIENG-6, CVE-2024-1234",
        "aistage-ais1 project 13",
    ],
)
def test_look_alikes_variables_and_keys_inside_other_urls_are_not_tickets(text):
    assert refs(text) == []


def test_tickets_group_by_environment_with_the_union_of_their_projects():
    groups = kt.group_tickets([
        {"ticket": "AIENG-1", "environment": "aistage-ais1", "project": "13"},
        {"ticket": "AIENG-2", "environment": "aisqa2-ais2", "project": "7"},
        {"ticket": "AIENG-3", "environment": "aistage-ais1", "project": "21"},
        {"ticket": "AIENG-4", "environment": "aistage-ais1", "project": "13"},
        {"ticket": "AIENG-5", "environment": "aistage-ais1", "project": None},
    ])
    assert groups == [
        {"environment": "aistage-ais1", "projects": ["13", "21"], "tickets": ["AIENG-1", "AIENG-3", "AIENG-4"]},
        {"environment": "aisqa2-ais2", "projects": ["7"], "tickets": ["AIENG-2"]},
        {"environment": None, "projects": [], "tickets": ["AIENG-5"]},
    ]


def test_an_entry_without_a_ticket_is_bad_input():
    with pytest.raises(kt.BadInput, match="needs a ticket"):
        kt.group_tickets([{"environment": "aistage-ais1", "project": "13"}])


def row(ticket: str, **changes: str) -> dict:
    base = {"ticket": ticket, "project": "13 (aistage-ais1)", "repro": "reproduced", "pr": "https://github.com/acme/x/pull/1",
            "screenshots": "/tmp/run/AIENG-1/", "tests": "1 failed then passed; pytest 40 passed", "skipped": "none"}
    return {**base, **changes}


def test_the_report_is_one_table_with_a_row_per_ticket():
    rows = [
        row("AIENG-1"),
        row("AIENG-2", repro="not reproduced: the export finishes on project 21", pr="none", screenshots="none", tests="not run", skipped="fix and PR: not reproduced"),
        row("AIENG-3", duplicateOf="AIENG-1"),
    ]
    text = kt.render_report(rows, ["AIENG-1", "AIENG-2", "AIENG-3"])
    lines = text.splitlines()
    assert lines[0] == "| Ticket | Project | Repro | PR | Screenshots | Tests | Skipped |"
    assert len(lines) == 5 and lines[3].startswith("| AIENG-2 | 13 (aistage-ais1) | not reproduced")
    assert lines[4].startswith("| AIENG-3 (duplicate of AIENG-1) |") and "pull/1" in lines[4]


def test_a_pipe_in_a_cell_does_not_break_the_table():
    assert "a \\| b" in kt.render_report([row("AIENG-1", tests="a | b")], [])


@pytest.mark.parametrize(
    ("rows", "expect", "message"),
    [
        ([row("AIENG-1", screenshots="")], [], "AIENG-1: no screenshots"),
        ([row("AIENG-1")], ["AIENG-1", "AIENG-2"], "no row for AIENG-2"),
        ([row("AIENG-1"), row("AIENG-3", duplicateOf="AIENG-1", pr="https://github.com/acme/x/pull/9")], [], "AIENG-3: duplicateOf AIENG-1 needs AIENG-1's row and the same PR"),
    ],
)
def test_a_missing_field_ticket_or_duplicate_pr_fails(rows, expect, message):
    with pytest.raises(kt.BadInput, match=message):
        kt.render_report(rows, expect)


def test_the_cli_parses_a_prompt_from_stdin():
    result = subprocess.run([sys.executable, str(SCRIPT), "parse", "--task-file", "-"], input="Triage AIENG-1, AIENG-2", capture_output=True, text=True, check=True)  # pragma: allowlist secret
    assert [t["ref"] for t in json.loads(result.stdout)] == ["AIENG-1", "AIENG-2"]


def test_the_cli_report_exits_2_on_bad_input(tmp_path, capsys):
    results = tmp_path / "results.json"
    results.write_text(json.dumps([row("AIENG-1")]))
    assert kt.main(["report", "--results", str(results), "--expect", "AIENG-1,AIENG-2"]) == 2
    assert "FAIL no row for AIENG-2" in capsys.readouterr().err
    results.write_text("{}")
    assert kt.main(["report", "--results", str(results)]) == 2


def test_fix_bug_runs_a_batch_of_tickets_one_after_another_after_one_shared_setup():
    text = FIX_BUG.read_text(encoding="utf-8")
    assert "kyber_tickets.py parse" in text and "kyber_tickets.py group" in text and "kyber_tickets.py report" in text
    assert "own branch" in text and "duplicate" in text
    assert "doesn't stop the others" in text
    assert "A single ticket runs the steps below unchanged" in text


def test_the_router_routes_several_tickets_to_one_fix_bug_batch():
    text = ROUTER.read_text(encoding="utf-8")
    assert "kyber_tickets.py parse" in text and "batch" in text
