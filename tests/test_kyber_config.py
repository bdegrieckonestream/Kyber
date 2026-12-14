"""Tests for skills/kyber/scripts/kyber_config.py, run against a small plugin tree built per test."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
from pathlib import Path

import jsonschema
import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_config.py"
spec = importlib.util.spec_from_file_location("kyber_config", SCRIPT)
kc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kc)

SCHEMA = json.loads((REPO_ROOT / "config" / "schema.json").read_text(encoding="utf-8"))
DEFAULTS = json.loads((REPO_ROOT / "config" / "defaults.json").read_text(encoding="utf-8"))


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def plugin(tmp_path: Path) -> Path:
    root = tmp_path / "plugin"
    shutil.copytree(REPO_ROOT / "config", root / "config")
    for name in ("pr", "tdd", "typescript-best-practices", "poteto-mode"):
        write(root / "skills" / name / "SKILL.md", f"---\nname: {name}\n---\n")
    for name in ("feature", "autopilot-stack", "autopilot-full"):
        write(root / "skills" / "poteto-mode" / "playbooks" / name / "PLAYBOOK.md", f"---\nname: {name}\n---\n")
    write(root / ".cursor-plugin" / "plugin.json", '{"version": "0.6.0"}')
    write(root / "extensions" / "base" / "tdd" / "SKILL.md", "base tdd\n")
    write(root / "extensions" / "base" / "typescript-best-practices" / "SKILL.md", "disabled base\n")
    return root


def layer(folder: Path, name: str, **manifest) -> Path:
    write(folder / "kyber-layer.json", json.dumps({"layerVersion": 1, "name": name, **manifest}))
    return folder


@pytest.fixture
def team(tmp_path: Path) -> Path:
    """A team repo hosting its layer in kyber/, the way onestream-developer will."""
    repo = tmp_path / "team-repo"
    layer(
        repo / "kyber",
        "team",
        kyber=">=0.6.0 <1.0.0",
        records="records",
        config={"pr": {"draft": True}, "git": {"baseBranch": "dev"}},
        slots={
            "ticket-tracker": {"skill": "../.claude/skills/jira/SKILL.md", "pattern": "AIENG-\\d+"},
            "docs-layout": {"rule": "docs/worklog/<date>-<topic>/"},
        },
    )
    write(repo / "kyber" / "extensions" / "pr" / "SKILL.md", "team pr\n")
    write(repo / "kyber" / "extensions" / "tdd" / "SKILL.md", "team tdd\n")
    write(repo / ".claude" / "skills" / "jira" / "SKILL.md", "jira\n")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


def user_config(home: Path, config: dict) -> None:
    write(home / "config.json", json.dumps(config))


def test_defaults_resolve_to_moderate_with_default_roles(plugin: Path, home: Path):
    run = kc.resolve(plugin, home, None)
    assert run["checkins"] == "moderate"
    assert run["stops"] == ["requirements", "spec", "pr"]
    assert run["roles"] == DEFAULTS["models"]["roles"]
    assert run["sources"]["user"] is None
    assert run["warnings"] == []


def test_user_config_merges_key_by_key(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "checkins": "none", "models": {"roles": {"bug-fix": "auto"}}})
    run = kc.resolve(plugin, home, None)
    assert run["checkins"] == "none" and run["stops"] == []
    assert run["roles"]["bug-fix"] == "auto"
    assert run["roles"]["feature, refactoring"] == "claude-opus-5-5-xhigh-fast"
    assert run["disabled"]["playbooks"] == ["autopilot-stack", "autopilot-full"]
    assert run["role_sources"]["bug-fix"] == "user"


def test_budget_lowers_default_roles_but_not_user_roles(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "models": {"budget": "medium", "roles": {"hillclimb": "claude-opus-5-5-xhigh-fast"}}})
    roles = kc.resolve(plugin, home, None)["roles"]
    assert roles["feature, refactoring"] == "claude-opus-5-5-high-fast"
    assert roles["swarm workers"] == "claude-opus-5-5-medium-fast"
    assert roles["arena runners"] == ["claude-fable-5-2-medium", "claude-opus-5-5-medium-fast", "gemini-4-neon-high"]
    assert roles["hillclimb"] == "claude-opus-5-5-xhigh-fast"


def test_small_budget_floors_at_low():
    assert kc.shift("claude-opus-5-5-high-fast", 2) == "claude-opus-5-5-low-fast"
    assert kc.shift("claude-opus-5-5-low-fast", 2) == "claude-opus-5-5-low-fast"
    assert kc.shift("gpt-5.6-sol-max", 0) == "gpt-5.6-sol-xhigh"
    assert kc.shift("composer-2.5", 1) == "composer-2.5"


def test_available_slugs_snap_down_or_warn(plugin: Path, home: Path):
    available = {"claude-opus-5-5-high-fast", "claude-opus-5-5-medium-fast", "claude-fable-5-2-high"}
    run = kc.resolve(plugin, home, available)
    assert run["roles"]["bug-fix"] == "claude-opus-5-5-high-fast"
    assert any("gemini-4-neon-xhigh is not an available model" in w for w in run["warnings"])
    assert run["models_checked"] is True


def test_blocked_slugs_leave_roles(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "models": {"blocked": ["gemini-*", "claude-opus-5-5-high-fast"]}})
    roles = kc.resolve(plugin, home, None)["roles"]
    assert roles["arena cross-judge pool"] == ["inherit-parent"]
    assert roles["arena runners"] == ["claude-fable-5-2-high"]
    assert roles["swarm workers"] == "inherit-parent"


def test_extensions_base_alone_without_layers(plugin: Path, home: Path):
    exts = kc.resolve(plugin, home, None)["extensions"]
    assert exts == {"tdd": {"layer": "base", "path": str(plugin / "extensions/base/tdd/SKILL.md")}}


def test_extensions_personal_then_layer_then_base(plugin: Path, home: Path, team: Path):
    user_config(home, {"schemaVersion": 1, "layers": [str(team)]})
    exts = kc.resolve(plugin, home, None)["extensions"]
    assert exts["pr"] == {"layer": "team", "path": str(team / "kyber/extensions/pr/SKILL.md")}
    assert exts["tdd"]["layer"] == "team"
    assert "typescript-best-practices" not in exts

    write(home / "extensions" / "pr" / "SKILL.md", "my pr\n")
    exts = kc.resolve(plugin, home, None)["extensions"]
    assert exts["pr"] == {"layer": "personal", "path": str(home / "extensions/pr/SKILL.md")}
    assert exts["tdd"]["layer"] == "team"


def test_layer_entry_may_name_the_layer_folder_or_its_repo(plugin: Path, home: Path, team: Path):
    for entry in (str(team), str(team / "kyber")):
        user_config(home, {"schemaVersion": 1, "layers": [entry]})
        run = kc.resolve(plugin, home, None)
        assert [layer["name"] for layer in run["layers"]] == ["team"]
        assert run["layers"][0]["path"] == str(team / "kyber")
        assert run["layers"][0]["records"] == str(team / "kyber" / "records")
        assert run["warnings"] == []


def test_layers_apply_config_under_the_user(plugin: Path, home: Path, team: Path):
    user_config(home, {"schemaVersion": 1, "layers": [str(team)]})
    run = kc.resolve(plugin, home, None)
    assert run["pr"] == {"draft": True} and run["git"] == {"baseBranch": "dev"}

    user_config(home, {"schemaVersion": 1, "layers": [str(team)], "pr": {"draft": False}})
    assert kc.resolve(plugin, home, None)["pr"] == {"draft": False}


def test_first_listed_layer_wins(plugin: Path, home: Path, team: Path, tmp_path: Path):
    other = layer(tmp_path / "other", "other", config={"pr": {"draft": False}}, slots={"docs-layout": {"rule": "docs/specs/"}})
    write(other / "extensions" / "pr" / "SKILL.md", "other pr\n")
    user_config(home, {"schemaVersion": 1, "layers": [str(team), str(other)]})
    run = kc.resolve(plugin, home, None)
    assert run["pr"]["draft"] is True
    assert run["extensions"]["pr"]["layer"] == "team"
    assert run["slots"]["docs-layout"]["source"] == "team"

    user_config(home, {"schemaVersion": 1, "layers": [str(other), str(team)]})
    run = kc.resolve(plugin, home, None)
    assert run["pr"]["draft"] is False and run["extensions"]["pr"]["layer"] == "other"


def test_layer_skills_can_be_disabled_and_extended(plugin: Path, home: Path, tmp_path: Path):
    repo = tmp_path / "skill-repo"
    team = layer(repo / "kyber", "team", skills=["skills", "../.claude/skills"])
    for skill in ("batch-publish", "design-patterns", "designflow"):
        folder = "kyber/skills" if skill == "batch-publish" else ".claude/skills"
        write(repo / folder / skill / "SKILL.md", f"---\nname: {skill}\n---\n")
    write(team / "extensions" / "design-patterns" / "SKILL.md", "gate\n")
    write(team / "extensions" / "not-a-skill" / "SKILL.md", "orphan\n")
    write(home / "extensions" / "batch-publish" / "SKILL.md", "mine\n")
    user_config(home, {"schemaVersion": 1, "layers": [str(repo)], "disabled": {"skills": ["designflow"]}})
    run = kc.resolve(plugin, home, None)
    assert run["skills"] == {
        "batch-publish": {"layer": "team", "path": str(repo / "kyber/skills/batch-publish/SKILL.md")},
        "design-patterns": {"layer": "team", "path": str(repo / ".claude/skills/design-patterns/SKILL.md")},
    }
    assert run["extensions"]["design-patterns"] == {"layer": "team", "path": str(team / "extensions/design-patterns/SKILL.md")}
    assert run["extensions"]["batch-publish"]["layer"] == "personal"
    assert "not-a-skill" not in run["extensions"] and "designflow" not in run["extensions"]
    assert run["warnings"] == []
    text = kc.render_text(run)
    assert "# layer skills" in text and f"design-patterns: {repo / '.claude/skills/design-patterns/SKILL.md'} (team)" in text


def test_layer_skills_first_wins_and_kyber_skills_win_over_all(plugin: Path, home: Path, tmp_path: Path):
    first = layer(tmp_path / "first", "first", skills=["one-skill", "missing"])
    write(first / "one-skill" / "SKILL.md", "first\n")
    second = layer(tmp_path / "second", "second", skills=["skills"])
    for skill in ("one-skill", "tdd"):
        write(second / "skills" / skill / "SKILL.md", "second\n")
    user_config(home, {"schemaVersion": 1, "layers": [str(first), str(second)]})
    run = kc.resolve(plugin, home, None)
    assert run["skills"] == {"one-skill": {"layer": "first", "path": str(first / "one-skill/SKILL.md")}}
    warnings = "\n".join(run["warnings"])
    assert f"layer 'first' skills entry {first / 'missing'} does not exist" in warnings
    assert "layer 'second' declares 'tdd', which kyber ships; kyber's is used" in warnings
    assert run["extensions"]["tdd"]["layer"] == "base"


def test_defaults_without_layers(plugin: Path, home: Path):
    run = kc.resolve(plugin, home, None)
    assert run["layers"] == [] and run["slots"] == {}
    assert run["pr"] == {"draft": False} and run["git"] == {"baseBranch": None}
    assert run["records"] == str(home / "records")


def test_broken_layers_are_skipped_with_a_warning(plugin: Path, home: Path, team: Path, tmp_path: Path):
    bad = layer(tmp_path / "bad", "base")
    clash = layer(tmp_path / "clash", "team")
    old = layer(tmp_path / "old", "old", kyber=">=1.0.0")
    user_config(home, {"schemaVersion": 1, "layers": [str(tmp_path / "nowhere"), str(bad), str(team), str(clash), str(old)]})
    run = kc.resolve(plugin, home, None)
    assert [layer["name"] for layer in run["layers"]] == ["team", "old"]
    warnings = "\n".join(run["warnings"])
    assert "has no kyber-layer.json" in warnings
    assert "layer 'base'" in warnings and "is invalid" in warnings
    assert "repeats a layer name" in warnings
    assert "layer 'old' wants kyber >=1.0.0; this is 0.6.0" in warnings


def test_layer_config_must_match_the_schema(plugin: Path, home: Path, tmp_path: Path):
    bad = layer(tmp_path / "bad", "bad", config={"pr": {"draft": "yes"}})
    user_config(home, {"schemaVersion": 1, "layers": [str(bad)]})
    run = kc.resolve(plugin, home, None)
    assert run["layers"] == [] and any("bad.config.pr.draft must be a boolean" in w for w in run["warnings"])


def test_slots_user_fill_wins_and_paths_resolve(plugin: Path, home: Path, team: Path):
    user_config(home, {"schemaVersion": 1, "layers": [str(team)]})
    slots = kc.resolve(plugin, home, None)["slots"]
    assert slots["ticket-tracker"] == {
        "source": "team",
        "skill": str(team / ".claude/skills/jira/SKILL.md"),
        "pattern": "AIENG-\\d+",
    }
    assert "ui-proof" not in slots

    write(home / "skills" / "ui" / "SKILL.md", "ui\n")
    user_config(home, {
        "schemaVersion": 1,
        "layers": [str(team)],
        "slots": {"ui-proof": {"skill": "skills/ui", "when": "the diff changes screens"}, "docs-layout": {"rule": "docs/specs/"}},
    })
    run = kc.resolve(plugin, home, None)
    assert run["slots"]["ui-proof"] == {"source": "personal", "skill": str(home / "skills/ui/SKILL.md"), "when": "the diff changes screens"}
    assert run["slots"]["docs-layout"] == {"source": "personal", "rule": "docs/specs/"}
    assert run["warnings"] == []


def test_slot_skill_names_pass_through_and_missing_paths_warn(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "slots": {"ticket-batch": {"skill": "jira-batch-publish"}, "ui-proof": {"skill": "~/nope/SKILL.md"}}})
    run = kc.resolve(plugin, home, None)
    assert run["slots"]["ticket-batch"]["skill"] == "jira-batch-publish"
    assert any("slot 'ui-proof' from personal" in w and "does not exist" in w for w in run["warnings"])


def test_records_setting(plugin: Path, home: Path, tmp_path: Path):
    user_config(home, {"schemaVersion": 1, "records": str(tmp_path / "rec")})
    assert kc.resolve(plugin, home, None)["records"] == str(tmp_path / "rec")


@pytest.mark.parametrize(
    "version, spec, ok",
    [((0, 6, 0), ">=0.6.0 <1.0.0", True), ((1, 0, 0), ">=0.6.0 <1.0.0", False), ((0, 5, 9), ">=0.6.0", False), ((0, 6, 0), "=0.6.0", True)],
)
def test_in_range(version, spec, ok):
    assert kc.in_range(version, spec) is ok


@pytest.mark.parametrize(
    "config, message",
    [
        ({"schemaVersion": 1, "checkins": "sometimes"}, "config.checkins must be one of"),
        ({"schemaVersion": 1, "colour": "blue"}, "config.colour is not a known key"),
        ({"schemaVersion": 1, "handle": "Ben"}, "config.handle 'Ben' does not match"),
        ({"schemaVersion": 1, "slots": {"reviewer": {"rule": "x"}}}, "config.slots.reviewer is not a known key"),
        ({"schemaVersion": 1, "slots": {"ui-proof": {}}}, "config.slots.ui-proof needs at least 1 keys"),
        ({"schemaVersion": 1, "pr": {"draft": "yes"}}, "config.pr.draft must be a boolean"),
        ({"schemaVersion": 1, "layers": [""]}, r"config.layers\[0\] must not be empty"),
        ({"schemaVersion": 2}, "config.schemaVersion must be 1"),
        ({"schemaVersion": 1, "models": {"roles": {"arena runners": []}}}, "needs at least 1 entries"),
    ],
)
def test_invalid_user_config_is_rejected(plugin: Path, home: Path, config: dict, message: str):
    user_config(home, config)
    with pytest.raises(kc.ConfigError, match=message):
        kc.resolve(plugin, home, None)


def test_unknown_disabled_name_warns(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "disabled": {"playbooks": ["no-such-playbook"]}})
    assert any("no-such-playbook" in w for w in kc.resolve(plugin, home, None)["warnings"])


@pytest.mark.parametrize(
    "config",
    [
        DEFAULTS,
        {"schemaVersion": 1, "checkins": "sometimes"},
        {"schemaVersion": 1, "handle": "Ben"},
        {"schemaVersion": 1, "layers": ["~/repos/team"], "records": "~/records"},
        {"schemaVersion": 1, "layers": [""]},
        {"schemaVersion": 1, "slots": {"ui-proof": {"skill": "x", "when": "y"}}},
        {"schemaVersion": 1, "slots": {"ui-proof": {}}},
        {"schemaVersion": 1, "slots": {"nope": {"rule": "x"}}},
        {"schemaVersion": 1, "pr": {"draft": True}, "git": {"baseBranch": "dev"}},
        {"schemaVersion": 1, "git": {"baseBranch": "a b"}},
        {"schemaVersion": 1, "models": {"blocked": ["gemini-*"], "budget": "tiny"}},
        {"schemaVersion": 1, "disabled": {"skills": ["a", "a"]}},
        {"schemaVersion": 1, "ticket": {"prompt": "yes"}},
        {"checkins": "none"},
    ],
)
def test_validator_agrees_with_jsonschema(config: dict):
    ours = kc.validate(config, SCHEMA, SCHEMA) == []
    theirs = jsonschema.Draft202012Validator(SCHEMA).is_valid(config)
    assert ours == theirs


def setup_args(**kwargs) -> argparse.Namespace:
    base = {"checkins": None, "budget": None, "handle": None, "layers": None, "records": None, "role": None, "dry_run": False}
    return argparse.Namespace(**{**base, **kwargs})


def test_setup_writes_only_non_default_keys_and_is_idempotent(plugin: Path, home: Path):
    result = kc.setup(plugin, home, setup_args(checkins="heavy", budget="large", handle="bdegrieck"), None)
    written = json.loads((home / "config.json").read_text(encoding="utf-8"))
    assert written == {"schemaVersion": 1, "checkins": "heavy", "handle": "bdegrieck"}
    assert result["written"] == str(home / "config.json")

    kc.setup(plugin, home, setup_args(checkins="heavy", budget="large", handle="bdegrieck"), None)
    assert json.loads((home / "config.json").read_text(encoding="utf-8")) == written

    kc.setup(plugin, home, setup_args(checkins="moderate", handle="none"), None)
    assert json.loads((home / "config.json").read_text(encoding="utf-8")) == {"schemaVersion": 1}


def test_setup_keeps_existing_user_keys(plugin: Path, home: Path):
    user_config(home, {"schemaVersion": 1, "models": {"blocked": ["gemini-*"]}})
    kc.setup(plugin, home, setup_args(budget="small"), None)
    written = json.loads((home / "config.json").read_text(encoding="utf-8"))
    assert written == {"schemaVersion": 1, "models": {"blocked": ["gemini-*"], "budget": "small"}}


def test_setup_refuses_unavailable_models_until_chosen(plugin: Path, home: Path):
    available = set()
    for slugs in DEFAULTS["models"]["roles"].values():
        available |= set(slugs if isinstance(slugs, list) else [slugs])
    available.discard("gemini-4-neon-xhigh")
    result = kc.setup(plugin, home, setup_args(checkins="heavy"), available)
    assert result["written"] is None and result["needs_choice"]
    assert not (home / "config.json").exists()

    roles = [
        "arena runners=claude-fable-5-2-high,claude-opus-5-5-high-fast",
        "arena cross-judge pool=claude-opus-5-5-high-fast",
        "interrogate reviewers=claude-fable-5-2-high,claude-opus-5-5-high-fast",
    ]
    result = kc.setup(plugin, home, setup_args(checkins="heavy", role=roles), available)
    assert result["needs_choice"] == []
    written = json.loads((home / "config.json").read_text(encoding="utf-8"))
    assert written["models"]["roles"]["arena cross-judge pool"] == ["claude-opus-5-5-high-fast"]


def test_cli_resolve_text_names_every_role(capsys, monkeypatch, home: Path):
    monkeypatch.setenv("KYBER_HOME", str(home))
    assert kc.main(["resolve"]) == 0
    out = capsys.readouterr().out
    for role in DEFAULTS["models"]["roles"]:
        assert f"\n{role}: " in out
    assert "ui-proof: base fallback" in out and "layers: none" in out and "pr.draft: no" in out


def test_setup_writes_layers_and_records(plugin: Path, home: Path, team: Path):
    kc.setup(plugin, home, setup_args(layers=f"{team}, ~/other", records="~/kyber-records"), None)
    written = json.loads((home / "config.json").read_text(encoding="utf-8"))
    assert written == {"schemaVersion": 1, "layers": [str(team), "~/other"], "records": "~/kyber-records"}
    kc.setup(plugin, home, setup_args(layers="none", records="none"), None)
    assert json.loads((home / "config.json").read_text(encoding="utf-8")) == {"schemaVersion": 1}


def test_layer_schema_matches_our_validator():
    layer_schema = json.loads((REPO_ROOT / "config" / "layer.schema.json").read_text(encoding="utf-8"))
    for manifest in (
        {"layerVersion": 1, "name": "team", "kyber": ">=0.6.0 <1.0.0", "config": {"pr": {}}, "slots": {"docs-layout": {}}},
        {"layerVersion": 1, "name": "personal"},
        {"layerVersion": 1, "name": "team", "kyber": "0.6"},
        {"layerVersion": 1, "name": "team", "config": {"handle": "x"}},
        {"layerVersion": 1, "name": "team", "skills": ["skills", "../.claude/skills"]},
        {"layerVersion": 1, "name": "team", "skills": "skills"},
        {"layerVersion": 1, "name": "team", "skills": [""]},
        {"name": "team"},
    ):
        ours = kc.validate(manifest, layer_schema, layer_schema) == []
        assert ours == jsonschema.Draft202012Validator(layer_schema).is_valid(manifest), manifest


def test_repo_config_resolves_without_warnings():
    run = kc.resolve(REPO_ROOT, Path("/nonexistent-kyber-home"), None)
    assert run["warnings"] == []
    assert set(run["extensions"]) == {p.parent.name for p in (REPO_ROOT / "extensions" / "base").glob("*/SKILL.md")}
    assert run["layers"] == [] and run["pr"] == {"draft": False} and run["skills"] == {}
