"""Tests for the record formats (kyber_records.py), the run writer (kyber_run.py) and scripts/check_records.py."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import check_records
from kyber_items import body, parse_frontmatter

REPO_ROOT = Path(__file__).parent.parent
SCRIPTS = REPO_ROOT / "skills" / "kyber" / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kr = load("kyber_records")
krun = load("kyber_run")

BEN = """---
title: "Spec missed the export button"
date: 2026-12-14
author: bdegrieck
status: open
category: requirement-miss
severity: high
caught-at: pr-review
earliest-catch: in-run
---

## What happened

The ticket asked for CSV export; the spec left it out.

## What was wanted

The requirements checkpoint lists every acceptance criterion from the ticket.
"""

SLOW = """---
title: "npm ci takes 19 minutes in a new worktree"
date: 2026-12-14
author: agent
status: open
category: slow
severity: medium
cost: "19 min"
cause: suspected
fix-target: "worktree setup in the build playbook"
savings: "up to 19 min per worktree"
---

## What happened

Install ran 19 minutes.

## Cause

Corrupted tarball retries (unverified).

## Fix

Reuse an existing install when lockfiles match.
"""


def check(name: str, text: str, siblings: set[str] | None = None) -> list[str]:
    return kr.validate_feedback(name, parse_frontmatter(text), body(text), siblings)


def test_valid_entries_pass():
    assert check("2026-12-14-spec-missed-export.md", BEN) == []
    assert check("2026-12-14-npm-ci-slow.md", SLOW) == []


@pytest.mark.parametrize(
    "name, old, new, error",
    [
        ("2026-12-14-x.md", "category: requirement-miss", "category: oops", "category must be one of"),
        ("2026-12-14-x.md", "caught-at: pr-review\n", "", "requirement-miss entries need caught-at"),
        ("2026-12-14-x.md", "earliest-catch: in-run", "earliest-catch: qa", "earliest-catch qa is later than caught-at pr-review"),
        ("2026-12-14-x.md", "category: requirement-miss", "category: clarity", "caught-at applies only to requirement-miss and defect"),
        ("2026-12-14-x.md", "status: open", "status: addressed", "status addressed needs a resolution"),
        ("2026-12-14-x.md", "author: bdegrieck", "author: Ben D", "author must be a lowercase handle"),
        ("2026-12-14-x.md", "severity: high", "severity: high\nmood: grumpy", "unknown key 'mood'"),
        ("2026-12-14-x.md", "## What was wanted", "## Wanted", "body needs a '## What was wanted' section"),
        ("2026-12-15-x.md", "title", "title", "does not match the file name's 2026-12-15"),
        ("2026-12-14-Bad_Name.md", "title", "title", "file name must be YYYY-MM-DD-<lowercase-slug>.md"),
        ("2026-12-14-x.md", "severity: high", "severity: high\nrelated:\n  - 2026-01-01-nope.md", "related names 2026-01-01-nope.md"),
        ("2026-12-14-x.md", "severity: high", "severity: high\nitems:\n  skill/kyber: \"2\"", "items.skill/kyber must be a positive integer"),
        ("2026-12-14-x.md", "severity: high", "severity: high\nrun: today", "is not a run id"),
    ],
)
def test_feedback_errors(name, old, new, error):
    errors = check(name, BEN.replace(old, new, 1), siblings=set())
    assert any(error in e for e in errors), errors


@pytest.mark.parametrize("key", ["cost", "cause", "fix-target", "savings"])
def test_slow_entries_need_the_slow_things_shape(key):
    lines = [line for line in SLOW.splitlines() if not line.startswith(f"{key}:")]
    errors = check("2026-12-14-x.md", "\n".join(lines) + "\n")
    assert f"slow entries need {key}" in errors


def test_slow_entries_need_cause_and_fix_sections():
    errors = check("2026-12-14-x.md", SLOW.replace("## Cause", "## Why"))
    assert "body needs a '## Cause' section" in errors


def test_principle_drift_needs_a_principle():
    text = BEN.replace("category: requirement-miss", "category: principle-drift").replace("caught-at: pr-review\nearliest-catch: in-run\n", "")
    assert check("2026-12-14-x.md", text) == ["principle-drift entries need principle (the principle broken)"]


def usage_file(*rows: str) -> str:
    return "\n".join(["# Usage 2026-12", "", kr.usage_header(), *rows]) + "\n"


ROW = "| 2026-12-14T19:04Z | 20261214-190400-ab12 | cloud | synapse | bug-fix | moderate | tdd, pr | kyber/pr | requirements=approved, pr=changed | 6 | 42 | pr | 0.5.0 |"


def test_usage_file_passes():
    assert kr.validate_usage("2026-12.md", usage_file()) == []
    assert kr.validate_usage("2026-12.md", usage_file(ROW)) == []


@pytest.mark.parametrize(
    "row, error",
    [
        (ROW.replace("2026-12-14T19:04Z", "2026-11-30T19:04Z"), "outside 2026-12"),
        (ROW.replace("cloud", "laptop"), "Where 'laptop' must be local or cloud"),
        (ROW.replace("requirements=approved", "requirements=ok"), "Checkpoints"),
        (ROW.replace("| 42 |", "| 4.2 |"), "Minutes '4.2' must be whole minutes"),
        (ROW.replace("| 0.5.0 |", "|"), "has 12 cells, expected 13"),
    ],
)
def test_usage_row_errors(row, error):
    errors = kr.validate_usage("2026-12.md", usage_file(row))
    assert any(error in e for e in errors), errors


def test_usage_file_errors():
    assert kr.validate_usage("december.md", "") == ["file name must be YYYY-MM.md"]
    assert "line 1: expected" in kr.validate_usage("2026-12.md", "# Usage 2026-11\n")[0]
    assert any("already has a line" in e for e in kr.validate_usage("2026-12.md", usage_file(ROW, ROW)))


@pytest.fixture
def plugin(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "plugin"
    (root / ".cursor-plugin").mkdir(parents=True)
    (root / ".cursor-plugin" / "plugin.json").write_text('{"version": "0.5.0"}', encoding="utf-8")
    for folder, version in (("skills/kyber", 2), ("skills/tdd", 1), ("skills/pr", 3), ("skills/poteto-mode/playbooks/bug-fix", 1), ("extensions/base/pr", 4)):
        entry = root / folder / ("PLAYBOOK.md" if "playbooks" in folder else "SKILL.md")
        entry.parent.mkdir(parents=True)
        entry.write_text(f'---\nname: x\nmetadata:\n  kyber-version: "{version}"\n---\n', encoding="utf-8")
    shutil.copytree(REPO_ROOT / "config", root / "config")
    (root / "feedback").mkdir()
    monkeypatch.setenv("KYBER_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("KYBER_RECORDS", raising=False)
    return root


class Clock:
    def __init__(self, start: dt.datetime):
        self.t = start

    def __call__(self) -> dt.datetime:
        return self.t

    def tick(self, minutes: float) -> None:
        self.t += dt.timedelta(minutes=minutes)


def cli(plugin: Path, *args: str) -> int:
    return krun.main(["--plugin", str(plugin), *args])


def test_full_run_writes_record_usage_and_feedback(plugin, monkeypatch, capsys):
    clock = Clock(dt.datetime(2026, 12, 14, 19, 4, tzinfo=dt.timezone.utc))
    monkeypatch.setattr(krun, "now", clock)
    assert cli(plugin, "start", "--where", "cloud", "--repo", "synapse", "--playbook", "bug-fix", "--checkins", "moderate", "--task", "Fix | export") == 0
    run_id = capsys.readouterr().out.strip()
    assert kr.RUN_ID.fullmatch(run_id)

    assert cli(plugin, "use", "--run", run_id, "tdd", "base/pr") == 0
    assert cli(plugin, "step", "--run", run_id, "start", "1", "Restate the goal", "--checkpoint", "requirements") == 0
    clock.tick(3)
    assert cli(plugin, "checkpoint", "--run", run_id, "requirements", "--outcome", "approved") == 0
    assert cli(plugin, "step", "--run", run_id, "end", "1") == 0
    assert cli(plugin, "step", "--run", run_id, "start", "2", "Reproduce", "--checkpoint", "verify") == 0
    clock.tick(30)
    assert cli(plugin, "step", "--run", run_id, "start", "2") == 0
    clock.tick(9)
    assert cli(plugin, "checkpoint", "--run", run_id, "verify", "--outcome", "passed") == 0
    assert cli(plugin, "checkpoint", "--run", run_id, "pr", "--outcome", "changed", "--note", "retitled") == 0
    assert cli(
        plugin, "feedback", "--run", run_id, "--author", "agent", "--category", "bottleneck", "--severity", "medium",
        "--title", "No ready sim on the cloud agent", "--happened", "Waited 30 min for a sim.", "--cost", "30 min",
        "--cause", "measured", "--cause-text", "No prebuilt sim image.", "--fix-target", "cloud agent image",
        "--savings", "30 min per UI run", "--fix", "Bake the sim into the image.",
    ) == 0
    entry = Path(capsys.readouterr().out.strip())
    records = Path(krun.kyber_home()) / "records"
    assert entry.parent == records / "feedback"
    assert list((plugin / "feedback").iterdir()) == []
    fm = parse_frontmatter(entry.read_text(encoding="utf-8"))
    assert fm["run"] == run_id and fm["repo"] == "synapse" and fm["playbook"] == "bug-fix"
    assert fm["items"] == {"skill/kyber": 2, "skill/tdd": 1, "skill/pr": 3, "playbook/bug-fix": 1, "extension/base/pr": 4}
    assert fm["date"] == dt.date(2026, 12, 14)

    clock.tick(2)
    assert cli(plugin, "finish", "--run", run_id, "--outcome", "pr", "--pr", "https://example.invalid/pr/1") == 0
    out = capsys.readouterr().out
    assert "| 2 | Reproduce | verify |" in out and "| 2 | unfinished |" in out
    assert "Fix \\| export" in out

    usage = records / "usage" / "2026-12.md"
    text = usage.read_text(encoding="utf-8")
    assert kr.validate_usage(usage.name, text) == []
    assert text.splitlines()[-1] == (
        f"| 2026-12-14T19:04Z | {run_id} | cloud | synapse | bug-fix | moderate | tdd, pr | base/pr "
        "| requirements=approved, pr=changed | 2 | 44 | pr | 0.5.0 |"
    )
    record = json.loads((Path(krun.kyber_home()) / "runs" / f"{run_id}.json").read_text(encoding="utf-8"))
    assert record["steps"][1]["attempts"] == 2
    assert record["feedback"] == [f"feedback/{entry.name}"]
    assert (Path(krun.kyber_home()) / "runs" / f"{run_id}.md").is_file()
    assert check_records.run(records) == []

    assert cli(plugin, "finish", "--run", run_id, "--outcome", "pr") == 2
    assert "already finished" in capsys.readouterr().err


def test_feedback_refuses_an_entry_ci_would_reject(plugin, capsys):
    code = cli(
        plugin, "feedback", "--author", "bdegrieck", "--category", "defect", "--severity", "high",
        "--title", "Off by one", "--happened", "Pagination skipped a row.", "--wanted", "All rows.",
    )
    assert code == 2
    assert "defect entries need caught-at" in capsys.readouterr().err
    assert not (Path(krun.kyber_home()) / "records" / "feedback").exists()


def test_feedback_names_do_not_collide(plugin, capsys):
    args = ("feedback", "--author", "bdegrieck", "--category", "clarity", "--severity", "low", "--title", "Grill answer unclear",
            "--happened", "Jargon.", "--wanted", "Plain words.")
    assert cli(plugin, *args) == 0 and cli(plugin, *args) == 0
    first, second = capsys.readouterr().out.split()
    assert first != second and second.endswith("-2.md")


def test_update_folds_a_repeat_into_what_happened(plugin, tmp_path):
    entry = plugin / "feedback" / "2026-12-14-npm-ci-slow.md"
    entry.write_text(SLOW, encoding="utf-8")
    assert cli(plugin, "update", str(entry), "--note", "Again: 21 min.") == 0
    text = entry.read_text(encoding="utf-8")
    happened = text.split("## What happened")[1].split("## Cause")[0]
    assert "**Update, " in happened and "Again: 21 min." in happened
    assert check("2026-12-14-npm-ci-slow.md", text) == []


def test_records_default_to_kyber_home_even_in_a_plugin_clone(plugin, monkeypatch, tmp_path):
    assert (plugin / "feedback").is_dir()
    assert krun.records_root(None) == krun.kyber_home() / "records"
    monkeypatch.setenv("KYBER_RECORDS", str(tmp_path / "env"))
    assert krun.records_root(None) == tmp_path / "env"
    assert krun.records_root(tmp_path / "arg") == tmp_path / "arg"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@example.invalid", "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(repo)})


def test_usage_files_are_append_only(tmp_path):
    repo = tmp_path / "repo"
    (repo / "usage").mkdir(parents=True)
    usage = repo / "usage" / "2026-12.md"
    usage.write_text(usage_file(ROW), encoding="utf-8")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "pr")
    appended = ROW.replace("20261214-190400-ab12", "20261214-200000-cd34").replace("19:04Z", "20:00Z")
    usage.write_text(usage_file(ROW, appended), encoding="utf-8")
    assert check_records.run(repo, "main") == []
    usage.write_text(usage_file(appended), encoding="utf-8")
    assert any("append-only" in e for e in check_records.run(repo, "main"))


def test_check_records_reports_bad_entries(tmp_path):
    (tmp_path / "feedback").mkdir()
    (tmp_path / "feedback" / "README.md").write_text("not an entry", encoding="utf-8")
    (tmp_path / "feedback" / "2026-12-14-x.md").write_text("no frontmatter", encoding="utf-8")
    (tmp_path / "feedback" / "notes.txt").write_text("", encoding="utf-8")
    errors = check_records.run(tmp_path)
    assert any("feedback/2026-12-14-x.md: no frontmatter" in e for e in errors)
    assert any("feedback/notes.txt: only Markdown" in e for e in errors)
    assert len(errors) == 2


def test_repo_records_pass():
    assert check_records.run(REPO_ROOT) == []
