"""Tests for the retro helpers (kyber_retro.py) and the record pieces the retro relies on."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

import check_items
import check_records
from kyber_items import SKILL, ItemRef, body, parse_frontmatter

REPO_ROOT = Path(__file__).parent.parent
SCRIPTS = REPO_ROOT / "skills" / "kyber" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kr = load("kyber_records")
krun = load("kyber_run")
retro = load("kyber_retro")

TODAY = dt.date(2026, 12, 14)


def skill_text(name: str, version: int = 1, extra: str = "", extends: str | None = None) -> str:
    ext = f"  extends: {extends}\n" if extends else ""
    return (
        f"---\nname: {name}\ndescription: Fixture skill {name}.\nmetadata:\n"
        f'  kyber-version: "{version}"\n{extra}  origin: kyber\n{ext}---\n\n# {name}\n'
    )


def entry(title: str, category: str = "friction", severity: str = "medium", author: str = "someone", status: str = "open", **extra) -> str:
    fm = {"title": title, "date": dt.date(2026, 12, 1), "author": author, "status": status, "category": category, "severity": severity}
    if status != "open":
        fm["resolution"] = "retro PR"
    fm.update({k.replace("_", "-"): v for k, v in extra.items()})
    sections = {kr.HAPPENED: "It happened."}
    if category in kr.COST_SHAPED:
        fm.setdefault("cost", "unmeasured")
        fm.setdefault("cause", "suspected")
        fm.setdefault("fix-target", "somewhere")
        fm.setdefault("savings", "unmeasured")
        sections.update({kr.CAUSE: "A cause.", kr.FIX: "A fix."})
    else:
        sections[kr.WANTED] = "Something else."
    return kr.render_feedback(fm, sections)


def row(started: str, run: str, skills: str = "-", extensions: str = "-", checkpoints: str = "-", checkins: str = "moderate") -> list[str]:
    return [started, run, "cloud", "app", "bug-fix", checkins, skills, extensions, checkpoints, "4", "30", "pr", "0.7.0"]


@pytest.fixture
def kyber(tmp_path: Path, monkeypatch) -> dict:
    """A base plugin, the user's KYBER_HOME, and one team layer (`team`) in its own repo with a records folder."""
    plugin = tmp_path / "kyber"
    for name in ("kyber", "tdd", "pr", "why", "typescript-best-practices"):
        os.makedirs(plugin / "skills" / name)
        (plugin / "skills" / name / "SKILL.md").write_text(skill_text(name), encoding="utf-8")
    playbook = plugin / "skills" / "kyber" / "playbooks" / "retro"
    os.makedirs(playbook)
    (playbook / "PLAYBOOK.md").write_text(skill_text("retro"), encoding="utf-8")
    shutil.copytree(REPO_ROOT / "config", plugin / "config")
    (plugin / ".cursor-plugin").mkdir()
    (plugin / ".cursor-plugin" / "plugin.json").write_text('{"version": "0.7.0"}', encoding="utf-8")
    (plugin / "PRINCIPLES.md").write_text("# Principles\n\n- `shift-left`: Catch it early.\n", encoding="utf-8")

    layer = tmp_path / "team-repo" / "kyber"
    os.makedirs(layer / "extensions" / "pr")
    (layer / "extensions" / "pr" / "SKILL.md").write_text(skill_text("pr", extends="pr"), encoding="utf-8")
    (layer / "kyber-layer.json").write_text(
        json.dumps({"layerVersion": 1, "name": "team", "kyber": ">=0.6.0 <1.0.0", "records": "records"}), encoding="utf-8"
    )
    home = tmp_path / "home"
    home.mkdir()
    (home / "config.json").write_text(json.dumps({"schemaVersion": 1, "layers": [str(tmp_path / "team-repo")]}), encoding="utf-8")
    monkeypatch.setenv("KYBER_HOME", str(home))
    monkeypatch.setenv("KYBER_RECORDS", "")
    for folder in (home / "records", layer / "records"):
        os.makedirs(folder / "feedback")
        os.makedirs(folder / "usage")
    return {"plugin": plugin, "home": home, "mine": home / "records", "team": layer / "records", "layer": layer}


def ctx(k: dict) -> dict:
    return retro.context(k["plugin"])


def write(records: Path, name: str, text: str) -> Path:
    path = records / "feedback" / name
    path.write_text(text, encoding="utf-8")
    return path


def add_rows(records: Path, *rows: list[str]) -> None:
    for cells in rows:
        krun.append_usage_row(records, cells)


def run_cli(k: dict, *args: str) -> int:
    return retro.main(["--kyber", str(k["plugin"]), *args])


# Reading entries and principles


def test_read_entry_matches_yaml_and_round_trips():
    texts = [
        entry("Plain"),
        entry("Colons: and 'quotes'", "defect", caught_at="pr-review", earliest_catch="in-run", related=["2026-12-01-a.md"]),
        entry("Cost shaped", "bottleneck", cost="36-69 s", cause="measured", fix_target="cloud image: bake it", savings="~1 min"),
        entry("With items", run="20261201-100000-abcd", items={"skill/tdd": 3, "extension/team/pr": 2}),
        entry("Drift", "principle-drift", principle="shift-left", status="dismissed"),
    ]
    for text in texts:
        fm, rest = kr.read_entry(text)
        assert fm == parse_frontmatter(text)
        assert rest == body(text)
        assert kr.render_feedback(fm, {}) + rest == text


def test_read_entry_refuses_what_it_cannot_read():
    with pytest.raises(ValueError):
        kr.read_entry("no frontmatter")
    with pytest.raises(ValueError):
        kr.read_entry("---\ntitle: x\n  - stray\n---\n")


def test_principles_file_lists_every_poteto_principle_skill():
    names = kr.load_principles(REPO_ROOT)
    skills = {p.parent.name.removeprefix("principle-") for p in (REPO_ROOT / "skills").glob("principle-*/SKILL.md")}
    assert skills and skills <= names
    assert {"shift-left", "evidence-before-claims", "hard-limits", "autonomy-on-evidence"} <= names


def test_principle_drift_must_cite_a_listed_principle(kyber):
    text = entry("Skipped the repro", category="principle-drift", principle="prove-it-works")
    fm, rest = kr.read_entry(text)
    principles = kr.load_principles(kyber["plugin"])
    assert kr.validate_feedback("2026-12-01-x.md", fm, rest, None, principles) == [
        "principle 'prove-it-works' is not a principle in PRINCIPLES.md"
    ]
    fm["principle"] = "shift-left"
    assert kr.validate_feedback("2026-12-01-x.md", fm, rest, None, principles) == []
    os.makedirs(kyber["plugin"] / "feedback")
    write(kyber["plugin"], "2026-12-01-x.md", text)
    assert any("not a principle" in e for e in check_records.run(kyber["plugin"]))


# Records folders and owners


def test_records_come_from_the_records_folders_never_the_plugin(kyber, monkeypatch):
    c = ctx(kyber)
    assert [(s["path"], s["label"]) for s in c["sources"]] == [(kyber["mine"].resolve(), "personal"), (kyber["team"].resolve(), "team")]
    assert c["destination"] == kyber["mine"].resolve()
    assert set(c["owners"]) == {"base", "personal", "team"}
    assert c["extensions"]["pr"]["layer"] == "team"

    config = {"schemaVersion": 1, "layers": [str(kyber["layer"].parent)], "records": str(kyber["team"])}
    (kyber["home"] / "config.json").write_text(json.dumps(config), encoding="utf-8")
    c = ctx(kyber)
    assert [s["label"] for s in c["sources"]] == ["team", "personal"] and c["destination"] == kyber["team"].resolve()

    monkeypatch.setenv("KYBER_RECORDS", str(kyber["home"] / "vm"))
    assert ctx(kyber)["destination"] == (kyber["home"] / "vm").resolve()
    assert retro.context(kyber["plugin"], [kyber["team"]])["sources"] == [{"path": kyber["team"].resolve(), "label": "team"}]


def test_entries_and_usage_read_from_every_folder_and_count_a_copy_once(kyber):
    write(kyber["mine"], "2026-12-01-a.md", entry("A"))
    write(kyber["team"], "2026-12-01-b.md", entry("B"))
    write(kyber["team"], "2026-12-01-a-copy.md", entry("A"))
    add_rows(kyber["mine"], row("2026-12-01T10:00Z", "20261201-100000-aaaa"))
    add_rows(kyber["team"], row("2026-12-01T10:00Z", "20261201-100000-aaaa"), row("2026-12-02T10:00Z", "20261202-100000-bbbb"))
    c = ctx(kyber)
    entries = retro.load_entries(c["sources"])
    assert [(e["name"], e["source"]) for e in entries] == [("2026-12-01-a.md", "personal"), ("2026-12-01-b.md", "team")]
    assert [r["Run"] for r in retro.load_usage(c["sources"])] == ["20261201-100000-aaaa", "20261202-100000-bbbb"]


def test_each_cluster_names_the_owner_whose_repo_its_change_goes_to(kyber):
    write(kyber["mine"], "2026-12-01-a.md", entry("Team fix", "slow", fix_target="team: worklog paths"))
    write(kyber["mine"], "2026-12-01-b.md", entry("PR rules", items={"skill/kyber": 4, "extension/team/pr": 1}))
    write(kyber["team"], "2026-12-01-c.md", entry("Base step", items={"skill/kyber": 4, "playbook/bug-fix": 1}))
    write(kyber["team"], "2026-12-01-d.md", entry("My branch rule", "slow", fix_target="personal: router extension"))
    write(kyber["team"], "2026-12-01-e.md", entry("Router", "slow", fix_target="Kyber router: ask once"))
    write(kyber["team"], "2026-12-01-f.md", entry("No clue"))
    groups = {c["label"]: c for c in retro.clusters(retro.load_entries(ctx(kyber)["sources"]), ["team"])}
    assert groups["team"]["owners"] == ["team"] and groups["team"]["owner_reason"] == "fix target names it"
    assert groups["PR rules"]["owners"] == ["team"] and groups["PR rules"]["owner_reason"] == "extension items in play"
    assert groups["Base step"]["owners"] == ["base"]
    assert groups["personal"]["owners"] == ["personal"]
    assert groups["Kyber router"]["owners"] == ["base"]
    assert groups["No clue"]["owners"] == []

    report = retro.build_report(ctx(kyber), TODAY, 60, 5)
    p = report["proposals"]
    assert list(p) == ["base", "personal", "team", "unassigned"]
    assert p["team"]["folder"] == str(kyber["layer"]) and len(p["team"]["clusters"]) == 2
    text = retro.render_report(report)
    assert "## Proposals by owner" in text and "unassigned (pick the owner in the proposal)" in text
    assert f"- {kyber['mine'].resolve()} (personal)" in text


# Bottleneck report


@pytest.mark.parametrize(
    "cost, minutes",
    [
        ("~74 s", 74 / 60),
        ("36-69 s (6-20 s quiet)", 52.5 / 60),
        ("About 24 min before the Docker pipe came up", 24),
        ("40+ min with no output", 40),
        ("45 s-2.2 min of a 145-200 s build", 45 / 60),
        ("6.0 min hung", 6),
        ("2 h", 120),
        ("unmeasured", None),
        ("Unmeasured; every agent-created worktree", None),
        ("1-133 timeout failures per full run", None),
        ("70.9 KB, 964 lines per dump", None),
        (None, None),
    ],
)
def test_cost_minutes(cost, minutes):
    got = retro.cost_minutes(cost)
    assert got == pytest.approx(minutes) if minutes is not None else got is None


def test_bottleneck_report_ranks_by_time_lost_and_counts_repeats(kyber, capsys):
    write(kyber["team"], "2026-12-01-sim.md", entry("No ready sim", "bottleneck", cost="30 min", fix_target="cloud image: bake the sim"))
    repeat = entry("Slow npm", "bottleneck", cost="~10 min", fix_target="laptop: scanner")
    repeat = repeat.replace("It happened.", "It happened.\n\n**Update, 2026-12-02.** Again.\n\n**Update, 2026-12-03.** Again.")
    write(kyber["mine"], "2026-12-01-npm.md", repeat)
    write(kyber["mine"], "2026-12-01-limit.md", entry("Tracker rate limit", "bottleneck", severity="high"))
    write(kyber["mine"], "2026-12-01-gone.md", entry("Fixed infra", "bottleneck", status="dismissed", cost="5 h"))
    write(kyber["mine"], "2026-12-01-lint.md", entry("Lint loop", "slow", cost="3 min"))
    assert run_cli(kyber, "bottlenecks", "--write") == 0
    path = kyber["mine"] / retro.BOTTLENECKS
    assert capsys.readouterr().out.strip() == str(path.resolve())
    text = path.read_text(encoding="utf-8")
    infra = text.split("## Infrastructure outside Kyber")[1].split("## Kyber's own process")[0]
    rows = [line for line in infra.splitlines() if line.startswith("| 1") or line.startswith("| 2") or line.startswith("| 3")]
    assert "[Slow npm](feedback/2026-12-01-npm.md)" in rows[0] and "| 3 | 30 min |" in rows[0]
    assert "[No ready sim](../../team-repo/kyber/records/feedback/2026-12-01-sim.md)" in rows[1] and "| 1 | 30 min |" in rows[1]
    assert "Tracker rate limit" in rows[2] and "unmeasured" in rows[2]
    assert "Fixed infra" not in text
    assert "1.0 h measured time lost across 2, 1 unmeasured" in infra
    assert "Lint loop" in text.split("## Kyber's own process")[1]
    assert not list(kyber["plugin"].rglob(retro.BOTTLENECKS))


def test_bottleneck_report_never_goes_into_the_plugin(kyber, capsys):
    assert run_cli(kyber, "bottlenecks", "--write", "--out", str(kyber["plugin"] / "feedback" / retro.BOTTLENECKS)) == 2
    assert "inside the plugin" in capsys.readouterr().err
    assert run_cli(kyber, "--records", str(kyber["plugin"]), "bottlenecks", "--write") == 2
    out = kyber["home"] / "reports" / retro.BOTTLENECKS
    assert run_cli(kyber, "bottlenecks", "--write", "--out", str(out)) == 0 and out.is_file()


# Clusters


def test_clusters_group_by_related_links_and_fix_target(kyber):
    mine = kyber["mine"]
    write(mine, "2026-12-01-a.md", entry("A", related=["2026-12-01-b.md"], severity="low"))
    write(mine, "2026-12-01-b.md", entry("B", severity="high"))
    write(mine, "2026-12-01-c.md", entry("C", "slow", author="agent", fix_target="worker brief: heartbeat"))
    write(mine, "2026-12-01-d.md", entry("D", "slow", author="agent", fix_target="Worker brief: retry fetch"))
    write(mine, "2026-12-01-e.md", entry("E", "bottleneck", fix_target="worker brief: lock"))
    write(mine, "2026-12-01-f.md", entry("F", status="addressed", related=["2026-12-01-b.md"]))
    write(mine, "2026-12-01-g.md", entry("G", "defect", caught_at="pr-review", earliest_catch="in-run"))
    write(kyber["team"], "2026-12-01-h.md", entry("H", related=["2026-12-01-b.md"], severity="low"))
    groups = retro.clusters(retro.load_entries(ctx(kyber)["sources"]))
    assert [[e["name"][-4:] for e in c["entries"]] for c in groups] == [["b.md", "a.md"], ["c.md", "d.md"], ["g.md"], ["h.md"]]
    assert groups[0]["label"] == "B" and groups[0]["severity"] == "high"
    assert groups[1]["label"] == "worker brief" and groups[1]["agent_only"]
    report = retro.render_report(retro.build_report(ctx(kyber), TODAY, 60, 5))
    assert "Shift left: `2026-12-01-g.md` was caught at pr-review; in-run could have caught it." in report


# Unused items


def test_unused_is_not_judged_before_usage_reaches_back_far_enough(kyber):
    add_rows(kyber["mine"], row("2026-11-01T10:00Z", "20261101-100000-aaaa", skills="tdd"))
    c = ctx(kyber)
    found = retro.unused(c, retro.load_usage(c["sources"]), TODAY, 60)
    assert not found["enough_history"] and found["candidates"] == []


def test_unused_covers_base_skills_and_layer_extensions_with_their_owners(kyber):
    add_rows(kyber["mine"], row("2026-09-01T10:00Z", "20260901-100000-aaaa", skills="why"))
    add_rows(kyber["team"], row("2026-12-01T10:00Z", "20261201-100000-bbbb", skills="tdd", extensions="team/pr"))
    c = ctx(kyber)
    found = retro.unused(c, retro.load_usage(c["sources"]), TODAY, 60)
    assert found["enough_history"]
    assert [(i["item"], i["owner"], i["last_used"]) for i in found["candidates"]] == [("skill/why", "base", "2026-09-01")]

    add_rows(kyber["team"], row("2026-12-02T10:00Z", "20261202-100000-cccc", skills="pr"))
    rows = [r for r in retro.load_usage(c["sources"]) if r["Run"] != "20261201-100000-bbbb"]
    found = retro.unused(c, rows, TODAY, 60)
    assert ("extension/team/pr", "team") in [(i["item"], i["owner"]) for i in found["candidates"]]
    assert "skill/pr" not in [i["item"] for i in found["candidates"]]


def test_deprecate_tags_in_the_owners_folder_bumps_and_stays_valid(kyber, capsys):
    add_rows(kyber["mine"], row("2026-09-01T10:00Z", "20260901-100000-aaaa", skills="pr"), row("2026-12-01T10:00Z", "20261201-100000-bbbb", skills="tdd"))
    assert run_cli(kyber, "deprecate", "why", "extension/team/pr", "--today", "2026-12-14") == 0
    out = capsys.readouterr().out
    assert "- skill `why` v1 → v2: tagged deprecated (unused for 60 days; no /kyber run loaded it since usage began on 2026-09-01." in out
    assert "- extension `team/pr` v1 → v2: tagged deprecated (unused for 60 days; no /kyber run loaded it" in out
    assert out.index("base (") < out.index("team (")
    path = kyber["plugin"] / "skills" / "why" / "SKILL.md"
    fm = parse_frontmatter(path.read_text(encoding="utf-8"))
    assert fm["metadata"]["kyber-version"] == "2"
    assert fm["metadata"]["deprecated"].startswith("2026-12-14: unused for 60 days")
    assert check_items.check_item(kyber["plugin"], ItemRef(SKILL, "why", "skills/why")) == []
    assert path.read_text(encoding="utf-8").endswith("# why\n")
    ext = parse_frontmatter((kyber["layer"] / "extensions" / "pr" / "SKILL.md").read_text(encoding="utf-8"))
    assert ext["metadata"]["kyber-version"] == "2" and ext["metadata"]["deprecated"].startswith("2026-12-14: unused")

    assert run_cli(kyber, "deprecate", "tdd", "--today", "2026-12-14") == 2
    assert "not unused for 60 days" in capsys.readouterr().err
    assert run_cli(kyber, "deprecate", "why", "--today", "2026-12-14") == 2
    assert "already tagged" in capsys.readouterr().err
    assert run_cli(kyber, "deprecate", "extension/other/pr") == 2
    assert "no extension/other/pr" in capsys.readouterr().err


def test_a_tagged_skill_used_again_is_listed_for_lifting(kyber, capsys):
    path = kyber["plugin"] / "skills" / "why" / "SKILL.md"
    path.write_text(skill_text("why", 2, '  deprecated: "2026-11-01: unused for 60 days; x"\n'), encoding="utf-8")
    add_rows(kyber["team"], row("2026-11-20T10:00Z", "20261120-100000-aaaa", skills="why"))
    c = ctx(kyber)
    found = retro.unused(c, retro.load_usage(c["sources"]), TODAY, 60)
    assert [(i["item"], i["owner"]) for i in found["lift"]] == [("skill/why", "base")]
    assert run_cli(kyber, "deprecate", "--lift", "why") == 0
    fm = parse_frontmatter(path.read_text(encoding="utf-8"))
    assert "deprecated" not in fm["metadata"] and fm["metadata"]["kyber-version"] == "3"


# Check-in loosening


def test_loosening_counts_unchanged_approvals_in_a_row_and_goes_to_the_users_config(kyber):
    rows = [row(f"2026-12-0{i}T10:00Z", f"2026120{i}-100000-aaa{i}", checkpoints=cp) for i, cp in enumerate(
        [
            "requirements=approved, spec=changed, pr=approved",
            "requirements=approved, spec=approved, pr=approved",
            "requirements=approved, pr=approved",
            "requirements=approved, spec=approved, pr=rejected",
            "-",
            "requirements=approved, spec=approved, pr=approved",
        ],
        start=1,
    )]
    add_rows(kyber["mine"], *rows, row("2026-12-09T10:00Z", "20261209-100000-bbbb", checkins="none"))
    sources = ctx(kyber)["sources"]
    [level] = retro.loosening(retro.load_usage(sources), 3)
    by_tag = {c["tag"]: c for c in level["checkpoints"]}
    assert level["level"] == "moderate" and level["runs"] == 6
    assert by_tag["requirements"]["streak"] == 5 and by_tag["requirements"]["candidate"]
    assert (by_tag["spec"]["streak"], by_tag["spec"]["stops"]) == (3, 4) and by_tag["spec"]["candidate"]
    assert by_tag["pr"]["streak"] == 1 and not by_tag["pr"]["candidate"]
    assert level["propose_level"] is None
    add_rows(kyber["team"], *[row(f"2026-12-1{i}T10:00Z", f"2026121{i}-100000-ccc{i}", checkpoints="pr=approved") for i in range(3)])
    [level] = retro.loosening(retro.load_usage(sources), 3)
    assert level["propose_level"] == "none"
    report = retro.build_report(ctx(kyber), TODAY, 60, 3)
    assert report["proposals"] == {
        "personal": {"folder": str(kyber["home"]), "repo": None, "clusters": [], "deprecate": [], "lift": [], "checkins": "none"}
    }


# Collecting run records


def finished_run(plugin: Path, records: Path, capsys, feedback_title: str | None = None) -> str:
    def cli(*args: str) -> int:
        return krun.main(["--plugin", str(plugin), "--records", str(records), *args])

    assert cli("start", "--where", "cloud", "--repo", "app", "--playbook", "bug-fix", "--checkins", "moderate") == 0
    run_id = capsys.readouterr().out.strip()
    assert cli("use", "--run", run_id, "tdd") == 0
    assert cli("checkpoint", "--run", run_id, "requirements", "--outcome", "approved") == 0
    if feedback_title:
        assert cli(
            "feedback", "--run", run_id, "--author", "agent", "--category", "bottleneck", "--severity", "medium",
            "--title", feedback_title, "--happened", "Waited for a sim.", "--cost", "30 min", "--cause", "measured",
            "--cause-text", "No image.", "--fix-target", "cloud image", "--savings", "30 min", "--fix", "Bake it.",
            "--related", "2026-01-01-elsewhere.md",
        ) == 2
        assert cli(
            "feedback", "--run", run_id, "--author", "agent", "--category", "bottleneck", "--severity", "medium",
            "--title", feedback_title, "--happened", "Waited for a sim.\n\n```\nlog line\n```", "--cost", "30 min",
            "--cause", "measured", "--cause-text", "No image.", "--fix-target", "cloud image", "--savings", "30 min",
            "--fix", "Bake it.",
        ) == 0
    capsys.readouterr()
    assert cli("finish", "--run", run_id, "--outcome", "pr") == 0
    capsys.readouterr()
    return run_id


def test_collect_brings_a_cloud_runs_usage_and_feedback_into_the_records_folder(kyber, tmp_path, capsys):
    vm = tmp_path / "vm-records"
    os.makedirs(vm / "feedback")
    first = finished_run(kyber["plugin"], vm, capsys, "No ready sim on the cloud agent")
    second = finished_run(kyber["plugin"], vm, capsys)
    markdown = (krun.kyber_home() / "runs" / f"{first}.md").read_text(encoding="utf-8")
    assert krun.RUN_MARKER in markdown and "````markdown" in markdown and "log line" in markdown
    pr = tmp_path / "pr.md"
    other = (krun.kyber_home() / "runs" / f"{second}.md").read_text(encoding="utf-8")
    pr.write_text(("Summary of the change.\n\n" + markdown + "\n" + other).replace("\n", "\r\n"), encoding="utf-8")

    assert run_cli(kyber, "collect", "--file", str(pr)) == 0
    log = capsys.readouterr().out
    assert f"usage {first}: appended to {kyber['mine'].resolve() / 'usage'}" in log and f"usage {second}: appended" in log
    sources = ctx(kyber)["sources"]
    assert retro.known_runs(sources) == {first, second}
    [collected] = list((kyber["mine"] / "feedback").glob("*.md"))
    assert collected.read_text(encoding="utf-8") == next((vm / "feedback").glob("*.md")).read_text(encoding="utf-8")
    assert check_records.run(kyber["mine"]) == []
    assert not list((kyber["plugin"]).rglob("2026-*.md")) and not (kyber["plugin"] / "usage").exists()

    usage_before = sorted(p.read_text(encoding="utf-8") for p in (kyber["mine"] / "usage").glob("*.md"))
    assert run_cli(kyber, "collect", "--file", str(pr)) == 0
    log = capsys.readouterr().out
    assert "already in a records folder" in log and "feedback" in log
    assert sorted(p.read_text(encoding="utf-8") for p in (kyber["mine"] / "usage").glob("*.md")) == usage_before
    assert len(list((kyber["mine"] / "feedback").glob("*.md"))) == 1


def test_collect_skips_what_a_layers_records_already_hold(kyber, tmp_path, capsys):
    run_id = finished_run(kyber["plugin"], kyber["team"], capsys, "Sim missing")
    record = tmp_path / "pr.md"
    record.write_text((krun.kyber_home() / "runs" / f"{run_id}.md").read_text(encoding="utf-8"), encoding="utf-8")
    assert run_cli(kyber, "collect", "--file", str(record)) == 0
    log = capsys.readouterr().out
    assert f"usage {run_id}: already in a records folder" in log
    assert f"already in a records folder as {kyber['team'].resolve() / 'feedback'}" in log
    assert not list((kyber["mine"] / "feedback").glob("*.md")) and not list((kyber["mine"] / "usage").glob("*.md"))


def test_collect_drops_related_links_the_folder_does_not_have_and_avoids_name_clashes(kyber):
    text = entry("Clash", related=["2026-01-01-missing.md"])
    log: list[str] = []
    write(kyber["mine"], "2026-12-01-clash.md", entry("Clash", author="agent"))
    retro.add_feedback(ctx(kyber), "2026-12-01-clash.md", text, log)
    target = kyber["mine"].resolve() / "feedback" / "2026-12-01-clash-2.md"
    assert log == [f"feedback 2026-12-01-clash.md: wrote {target} (dropped related 2026-01-01-missing.md, not in that folder)"]
    assert "related" not in kr.read_entry(target.read_text(encoding="utf-8"))[0]
    assert check_records.run(kyber["mine"]) == []


def test_collect_local_adds_finished_runs_no_records_folder_has(kyber, tmp_path, capsys):
    run_id = finished_run(kyber["plugin"], tmp_path / "elsewhere", capsys)
    assert run_cli(kyber, "collect", "--local") == 0
    assert run_id in retro.known_runs(ctx(kyber)["sources"])
    assert run_cli(kyber, "collect", "--local") == 0
    assert "appended" not in capsys.readouterr().out.split(f"usage {run_id}: appended", 1)[1]


def test_parse_run_texts_ignores_text_without_a_run_record():
    assert retro.parse_run_texts("Just a PR body.\n\n## Usage line\n\n| x |") == []


# Closing entries


def test_close_sets_status_and_resolution_in_place_and_keeps_the_body(kyber):
    path = write(kyber["team"], "2026-12-01-a.md", entry("A"))
    before = body(path.read_text(encoding="utf-8"))
    assert run_cli(kyber, "close", str(path), "--status", "addressed", "--resolution", "retro PR https://example.invalid/pr/9") == 0
    text = path.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    assert (fm["status"], fm["resolution"]) == ("addressed", "retro PR https://example.invalid/pr/9")
    assert body(text) == before
    assert check_records.run(kyber["team"]) == []


def test_report_renders_every_section_and_handles_empty_records(kyber):
    empty = retro.render_report(retro.build_report(ctx(kyber), TODAY, 60, 5))
    assert "0 open entries" in empty and "Not judged" in empty and "No runs at a level that stops." in empty
    assert "Nothing to propose." in empty
    write(kyber["mine"], "2026-12-01-a.md", entry("A"))
    write(kyber["team"], "2026-12-01-b.md", entry("B", "bottleneck", cost="5 min"))
    text = retro.render_report(retro.build_report(ctx(kyber), TODAY, 60, 5))
    assert "### C1: A" in text and "- 5 min: B" in text and "## Check-in loosening evidence" in text
    assert json.loads(json.dumps(retro.build_report(ctx(kyber), TODAY, 60, 5), default=str))["destination"]


def test_a_broken_config_stops_the_retro_with_a_clear_error(kyber, capsys):
    (kyber["home"] / "config.json").write_text('{"schemaVersion": 1, "checkins": "sometimes"}', encoding="utf-8")
    assert run_cli(kyber, "report") == 2
    assert "can't resolve Kyber's config" in capsys.readouterr().err


PERSONAL_OR_TEAM = re.compile(r"\bben\b|bdegrieck|onestream|synapse|xperiflow|os-test-ui|jira|\baieng\b", re.I)


@pytest.mark.parametrize("rel", ["skills/kyber/playbooks/retro/PLAYBOOK.md", "skills/kyber/scripts/kyber_retro.py"])
def test_the_retro_names_no_person_team_or_product(rel):
    assert PERSONAL_OR_TEAM.findall((REPO_ROOT / rel).read_text(encoding="utf-8")) == []


def test_the_plugin_ships_no_records_or_generated_report():
    assert not list(REPO_ROOT.rglob(retro.BOTTLENECKS))
    assert sorted(p.name for p in (REPO_ROOT / "feedback").iterdir()) == ["README.md"]
    assert sorted(p.name for p in (REPO_ROOT / "usage").iterdir()) == ["README.md"]
