"""Config on a cloud VM: the config repo, export, no-config handling, and per-role model fallbacks."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path

import jsonschema
import pytest

from test_cloud import capture, git, kc, plugin_with_config, repo_config, vm, write  # noqa: F401  (vm is a fixture)

REPO_ROOT = Path(__file__).parent.parent
SCHEMA = json.loads((REPO_ROOT / "config" / "schema.json").read_text(encoding="utf-8"))

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def make_config_repo(folder: Path, config: dict) -> Path:
    folder.mkdir(parents=True) # pragma: allowlist secret
    git(folder, "init", "-q")
    write(folder / "config.json", json.dumps(config))
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "config")
    return folder


def kyber_home(vm: dict) -> Path:
    return vm["home"] / ".kyber"


def test_a_cloud_run_reads_the_config_repo(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = make_config_repo(vm["tmp"] / "kyber-config", {"schemaVersion": 1, "checkins": "heavy", "handle": "ben"})
    monkeypatch.setenv("KYBER_CONFIG_REPO", str(remote))
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["checkins"] == "heavy" and run["handle"] == "ben"
    assert run["configFound"] is True and not [w for w in run["warnings"] if "config" in w]  # pragma: allowlist secret
    assert [c["kind"] for c in run["sources"]["configs"]] == ["config repo"]
    assert (kyber_home(vm) / "config-repo" / "config.json").is_file()


def test_the_precedence_is_repo_then_config_repo_then_personal(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = make_config_repo(vm["tmp"] / "kyber-config", {"schemaVersion": 1, "checkins": "heavy", "handle": "from-config-repo"})
    monkeypatch.setenv("KYBER_CONFIG_REPO", str(remote))
    write(kyber_home(vm) / "config.json", json.dumps({"schemaVersion": 1, "checkins": "none", "handle": "mine"}))
    repo_config(vm["workspace"], checkins="moderate")
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["checkins"] == "moderate"
    assert run["handle"] == "from-config-repo"
    assert [c["kind"] for c in run["sources"]["configs"]] == ["personal", "config repo", "repo"]


def test_the_config_repo_is_pulled_when_it_changes(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = make_config_repo(vm["tmp"] / "kyber-config", {"schemaVersion": 1, "checkins": "heavy"})
    monkeypatch.setenv("KYBER_CONFIG_REPO", str(remote))
    root = plugin_with_config(vm)
    assert kc.resolve(root, kyber_home(vm), None)["checkins"] == "heavy"
    write(remote / "config.json", json.dumps({"schemaVersion": 1, "checkins": "none"}))
    git(remote, "commit", "-qam", "change")
    fetched = kyber_home(vm) / "config-repo" / ".git" / "FETCH_HEAD"
    fetched.touch()
    os.utime(fetched, (0, 0))
    assert kc.resolve(root, kyber_home(vm), None)["checkins"] == "none"


def test_a_local_run_ignores_the_config_repo_unless_named(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KYBER_CLOUD", "0")
    monkeypatch.setenv("KYBER_CONFIG_REPO", "none")
    marker = vm["skill"] / ".config-repo"
    write(marker, str(make_config_repo(vm["tmp"] / "kyber-config", {"schemaVersion": 1, "checkins": "heavy"})))
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["configFound"] is False and run["checkins"] == "moderate" # pragma: allowlist secret


def test_the_config_repo_can_come_from_the_synced_skill_folder(vm: dict) -> None:
    remote = make_config_repo(vm["tmp"] / "kyber-config", {"schemaVersion": 1, "checkins": "heavy"})
    os.environ.pop("KYBER_CONFIG_REPO")
    write(vm["skill"] / ".config-repo", str(remote) + "\n")
    assert kc.config_repo_spec({}) == (str(remote), str(vm["skill"] / ".config-repo"))
    assert kc.resolve(plugin_with_config(vm), kyber_home(vm), None)["checkins"] == "heavy"


def test_the_config_repo_defaults_to_your_github_login(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir = vm["tmp"] / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text("#!/bin/sh\necho ben-gh\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("KYBER_CONFIG_REPO")
    assert kc.config_repo_spec({}) == ("ben-gh/kyber-config", "your GitHub login")


def test_an_unreachable_config_repo_warns_and_does_not_stop_the_run(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KYBER_CONFIG_REPO", str(vm["tmp"] / "no-such-config-repo"))
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["configFound"] is False  # pragma: allowlist secret
    assert any("couldn't update your config repo" in w for w in run["warnings"])


def test_a_repo_config_that_breaks_the_schema_is_skipped_with_a_warning(vm: dict) -> None:
    repo_config(vm["workspace"], checkins="sometimes")
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["checkins"] == "moderate" and run["configFound"] is False  # pragma: allowlist secret
    assert any("skipped" in w and "checkins" in w for w in run["warnings"])


def test_a_repo_config_that_is_not_json_is_skipped(vm: dict) -> None:
    write(vm["workspace"] / "app" / ".kyber" / "config.json", "{not json")
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), None)
    assert run["configFound"] is False and any("not valid JSON" in w for w in run["warnings"])  # pragma: allowlist secret


def test_your_own_broken_config_still_stops_the_run(vm: dict) -> None:
    write(kyber_home(vm) / "config.json", json.dumps({"schemaVersion": 1, "checkins": "sometimes"}))
    with pytest.raises(kc.ConfigError):
        kc.resolve(plugin_with_config(vm), kyber_home(vm), None)


def test_no_config_on_the_cloud_is_called_out_not_silent(vm: dict) -> None:
    root = plugin_with_config(vm)
    run = kc.resolve(root, kyber_home(vm), None)
    text = kc.render_text(run)
    assert run["cloud"] is True and run["configFound"] is False  # pragma: allowlist secret
    assert "config: none (defaults)" in text
    assert "no Kyber config found on this cloud VM" in text and "references/setup.md" in text
    repo_config(vm["workspace"], checkins="heavy")
    found = kc.render_text(kc.resolve(root, kyber_home(vm), None))
    assert "no Kyber config found" not in found and "app/.kyber/config.json" in found


def test_no_config_off_the_cloud_is_not_a_warning(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KYBER_CLOUD", "0")
    text = kc.render_text(kc.resolve(plugin_with_config(vm), kyber_home(vm), None))
    assert "no Kyber config found" not in text


def args(**kw) -> argparse.Namespace:
    base = dict(repo_dir=None, config_repo=None, create=False, push=False)  # pragma: allowlist secret
    return argparse.Namespace(**{**base, **kw})


def personal(vm: dict, **config) -> dict:
    data = {"schemaVersion": 1, **config}
    write(kyber_home(vm) / "config.json", json.dumps(data))
    return data


def test_export_needs_a_personal_config_and_a_target(vm: dict) -> None:
    with pytest.raises(kc.ConfigError, match="run /kyber setup"):
        kc.export(kyber_home(vm), args(repo_dir=str(vm["workspace"])))
    personal(vm)
    with pytest.raises(kc.ConfigError, match="name a target"):
        kc.export(kyber_home(vm), args())


def test_export_writes_a_repo_file_a_cloud_run_then_reads(vm: dict) -> None:
    data = personal(vm, checkins="heavy", models={"roles": {"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "auto"]}}})
    repo = vm["workspace"] / "app"
    repo.mkdir()
    result = kc.export(kyber_home(vm), args(repo_dir=str(repo)))
    assert json.loads((repo / ".kyber" / "config.json").read_text(encoding="utf-8")) == data
    assert result["repoFile"].endswith(".kyber/config.json") and result["pushed"] is False  # pragma: allowlist secret
    (kyber_home(vm) / "config.json").unlink()
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), {"claude-sonnet-5-5-high"})
    assert run["checkins"] == "heavy" and run["roles"]["bug-fix"] == "claude-sonnet-5-5-high"


def bare_remote(folder: Path) -> Path:
    folder.mkdir(parents=True)  # pragma: allowlist secret
    git(folder, "init", "-q", "--bare", "-b", "main")
    return folder


def test_export_to_a_config_repo_commits_but_only_pushes_when_told(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    remote = bare_remote(vm["tmp"] / "remote.git")
    seed = vm["tmp"] / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    write(seed / "README.md", "config\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "seed")
    git(seed, "push", "-q", str(remote), "main")
    personal(vm, checkins="heavy")
    result = kc.export(kyber_home(vm), args(config_repo=str(remote)))
    assert result["committed"] is True and result["pushed"] is False  # pragma: allowlist secret
    assert "config.json" not in git(vm["tmp"], "--git-dir", str(remote), "ls-tree", "--name-only", "main")
    assert (vm["skill"] / ".config-repo").read_text(encoding="utf-8").strip() == str(remote)

    again = kc.export(kyber_home(vm), args(config_repo=str(remote), push=True))  # pragma: allowlist secret
    assert again["pushed"] is True and again["committed"] is False  # pragma: allowlist secret
    assert "config.json" in git(vm["tmp"], "--git-dir", str(remote), "ls-tree", "--name-only", "main")

    shutil.rmtree(kyber_home(vm))
    monkeypatch.setenv("KYBER_CONFIG_REPO", str(remote))
    assert kc.resolve(plugin_with_config(vm), kyber_home(vm), None)["checkins"] == "heavy"


def test_export_to_a_missing_config_repo_explains_create(vm: dict) -> None:
    personal(vm)
    with pytest.raises(kc.ConfigError, match="--create"):
        kc.export(kyber_home(vm), args(config_repo="someone/kyber-config-that-is-not-there"))


def test_export_from_the_command_line(vm: dict) -> None:
    personal(vm, checkins="heavy")
    repo = vm["workspace"] / "app"
    repo.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("KYBER_")}
    env.update({"HOME": str(vm["home"]), "KYBER_CLOUD": "1", "KYBER_CONFIG_REPO": "none", "KYBER_WORKSPACE": str(vm["workspace"]), "KYBER_CLONE": str(REPO_ROOT)})
    script = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_config.py"
    proc = capture([sys.executable, str(script), "export", "--repo-dir", str(repo)], env=env, cwd=vm["tmp"])
    assert proc.returncode == 0, proc.stderr
    assert (repo / ".kyber" / "config.json").is_file()


def roles_config(roles: dict, **extra) -> dict:
    return {"schemaVersion": 1, "models": {"roles": roles, **extra}}


def resolve_with(vm: dict, config: dict, available: set[str] | None) -> dict:
    write(kyber_home(vm) / "config.json", json.dumps(config))
    return kc.resolve(plugin_with_config(vm), kyber_home(vm), available)


def test_prefer_uses_the_first_model_the_session_can_run(vm: dict) -> None:
    config = roles_config({"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "auto"]}})
    run = resolve_with(vm, config, {"claude-sonnet-5-5-high"})
    assert run["roles"]["bug-fix"] == "claude-sonnet-5-5-high"
    assert not [w for w in run["warnings"] if "bug-fix" in w]


def test_prefer_falls_through_to_the_next_model_and_to_auto(vm: dict) -> None:
    config = roles_config({"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "gpt-5.5-high", "auto"]}})
    assert resolve_with(vm, config, {"gpt-5.5-high"})["roles"]["bug-fix"] == "gpt-5.5-high"
    run = resolve_with(vm, config, {"something-else"})
    assert run["roles"]["bug-fix"] == "auto"
    assert not [w for w in run["warnings"] if "bug-fix" in w]


def test_no_match_warns_and_uses_inherit_parent_instead_of_blocking(vm: dict) -> None:
    config = roles_config({"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "gpt-5.5-high"]}, "swarm workers": "claude-sonnet-5-5-high"})
    run = resolve_with(vm, config, {"something-else"})
    assert run["roles"]["bug-fix"] == "inherit-parent" and run["roles"]["swarm workers"] == "inherit-parent"
    warning = next(w for w in run["warnings"] if "'bug-fix'" in w)
    assert "claude-sonnet-5-5-high is not an available model" in warning and "gpt-5.5-high is not an available model" in warning
    assert "using inherit-parent" in warning


def test_a_default_role_the_session_lacks_falls_back_with_a_warning(vm: dict) -> None:
    run = kc.resolve(plugin_with_config(vm), kyber_home(vm), {"auto-only"})
    assert run["roles"]["bug-fix"] == "inherit-parent"
    assert any("'bug-fix'" in w and "using inherit-parent" in w for w in run["warnings"])


def test_a_blocked_candidate_is_skipped_for_the_next(vm: dict) -> None:
    config = roles_config({"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "gpt-5.5-high"]}}, blocked=["claude-sonnet-*"])
    run = resolve_with(vm, config, {"claude-sonnet-5-5-high", "gpt-5.5-high"})
    assert run["roles"]["bug-fix"] == "gpt-5.5-high"


def test_panel_entries_take_prefer_and_missing_members_drop_out(vm: dict) -> None:
    config = roles_config(
        {"arena runners": [{"prefer": ["claude-sonnet-5-5-high", "auto"]}, "gemini-4-neon-xhigh", "gpt-5.5-high"]}
    )
    run = resolve_with(vm, config, {"gpt-5.5-high"})
    assert run["roles"]["arena runners"] == ["auto", "gpt-5.5-high"]
    assert any("gemini-4-neon-xhigh" in w and "dropped from the panel" in w for w in run["warnings"])


def test_a_user_set_model_is_not_shifted_by_the_budget(vm: dict) -> None:
    config = {"schemaVersion": 1, "models": {"budget": "small", "roles": {"bug-fix": {"prefer": ["claude-sonnet-5-5-high"]}}}}
    assert resolve_with(vm, config, {"claude-sonnet-5-5-high"})["roles"]["bug-fix"] == "claude-sonnet-5-5-high"


def test_parse_role_takes_fallbacks_with_a_pipe() -> None:
    defaults = {"bug-fix": "x", "arena runners": ["a", "b"]}
    assert kc.parse_role("bug-fix=claude-sonnet-5-5-high|auto", defaults) == ("bug-fix", {"prefer": ["claude-sonnet-5-5-high", "auto"]})
    assert kc.parse_role("bug-fix=auto", defaults) == ("bug-fix", "auto")
    assert kc.parse_role("arena runners=m1|auto,m2", defaults) == ("arena runners", [{"prefer": ["m1", "auto"]}, "m2"])
    with pytest.raises(kc.ConfigError, match="SLUG\\|SLUG"):
        kc.parse_role("bug-fix=a,b", defaults)


def setup_args(**kw) -> argparse.Namespace:
    base = dict(checkins=None, budget=None, handle=None, layers=None, records=None, role=None, dry_run=False, repo=None)  # pragma: allowlist secret
    return argparse.Namespace(**{**base, **kw})


def test_setup_writes_fallback_roles(vm: dict) -> None:
    result = kc.setup(
        plugin_with_config(vm), kyber_home(vm), setup_args(role=["bug-fix=claude-sonnet-5-5-high|auto"]), {"claude-sonnet-5-5-high"}
    )
    written = json.loads((kyber_home(vm) / "config.json").read_text(encoding="utf-8"))
    assert written["models"]["roles"]["bug-fix"] == {"prefer": ["claude-sonnet-5-5-high", "auto"]}
    assert result["needs_choice"] == []


def test_cloud_setup_only_asks_about_roles_the_user_set(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    root = plugin_with_config(vm)
    cloud = kc.setup(root, kyber_home(vm), setup_args(checkins="heavy"), {"auto-only"})
    assert cloud["needs_choice"] == [] and cloud["written"] is not None
    chosen = kc.setup(root, kyber_home(vm), setup_args(role=["bug-fix=claude-sonnet-5-5-high"]), {"auto-only"})
    assert chosen["needs_choice"] and chosen["written"] is None
    monkeypatch.setenv("KYBER_CLOUD", "0")
    local = kc.setup(root, kyber_home(vm), setup_args(checkins="heavy"), {"auto-only"})
    assert local["needs_choice"]


def test_setup_to_a_repo_starts_from_that_repos_own_file(vm: dict) -> None:
    root = plugin_with_config(vm)
    write(kyber_home(vm) / "config.json", json.dumps({"schemaVersion": 1, "handle": "mine"}))
    repo = vm["workspace"] / "app"
    repo_config(vm["workspace"], checkins="none")
    kc.setup(root, kyber_home(vm), setup_args(budget="small", repo=str(repo)), None)
    written = json.loads((repo / ".kyber" / "config.json").read_text(encoding="utf-8"))
    assert written == {"schemaVersion": 1, "checkins": "none", "models": {"budget": "small"}}


@pytest.mark.parametrize(
    "roles",
    [
        {"bug-fix": {"prefer": ["claude-sonnet-5-5-high", "auto"]}},
        {"bug-fix": "auto"},
        {"arena runners": [{"prefer": ["a", "auto"]}, "b"]},
        {"bug-fix": {"prefer": []}},
        {"bug-fix": {}},
        {"bug-fix": ["a", "b"]},
        {"arena runners": []},
        {"bug-fix": {"prefer": ["A B"]}},
    ],
)
def test_the_schema_accepts_prefer_exactly_like_the_reference_validator(roles: dict) -> None:
    config = {"schemaVersion": 1, "models": {"roles": roles}}
    ours = kc.validate(config, SCHEMA, SCHEMA) == []
    assert ours == jsonschema.Draft202012Validator(SCHEMA).is_valid(config), roles
