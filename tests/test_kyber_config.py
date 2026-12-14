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
    write(root / "extensions" / "kyber" / "pr" / "SKILL.md", "team pr\n")
    write(root / "extensions" / "kyber" / "tdd" / "SKILL.md", "team tdd\n")
    write(root / "extensions" / "bdegrieck" / "pr" / "SKILL.md", "ben pr\n")
    write(root / "extensions" / "kyber" / "typescript-best-practices" / "SKILL.md", "disabled base\n")
    return root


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


def test_extensions_personal_then_team_then_base(plugin: Path, home: Path):
    exts = kc.resolve(plugin, home, None)["extensions"]
    assert exts["pr"]["layer"] == "team" and exts["tdd"]["layer"] == "team"
    assert "typescript-best-practices" not in exts
    assert "poteto-mode" not in exts

    user_config(home, {"schemaVersion": 1, "handle": "bdegrieck"})
    exts = kc.resolve(plugin, home, None)["extensions"]
    assert exts["pr"] == {"layer": "personal", "path": str(plugin / "extensions/bdegrieck/pr/SKILL.md")}
    assert exts["tdd"]["layer"] == "team"


@pytest.mark.parametrize(
    "config, message",
    [
        ({"schemaVersion": 1, "checkins": "sometimes"}, "config.checkins must be one of"),
        ({"schemaVersion": 1, "colour": "blue"}, "config.colour is not a known key"),
        ({"schemaVersion": 1, "handle": "kyber"}, "config.handle 'kyber' is not allowed"),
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
        {"schemaVersion": 1, "handle": "kyber"},
        {"schemaVersion": 1, "handle": "Ben"},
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
    base = {"checkins": None, "budget": None, "handle": None, "role": None, "dry_run": False}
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
    assert "pr: " in out and "(team)" in out


def test_repo_config_resolves_without_warnings():
    run = kc.resolve(REPO_ROOT, Path("/nonexistent-kyber-home"), None)
    assert run["warnings"] == []
    assert set(run["extensions"]) == {p.parent.name for p in (REPO_ROOT / "extensions" / "kyber").glob("*/SKILL.md")}
