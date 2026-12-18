"""Kyber from skills synced to a Cursor Cloud Agent VM, where `.plugin-root` names a folder on someone else's machine."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

from test_install_skills import capture, git, upstream  # noqa: F401  (upstream is a fixture)

REPO_ROOT = Path(__file__).parent.parent
SCRIPTS = REPO_ROOT / "skills" / "kyber" / "scripts"
spec = importlib.util.spec_from_file_location("kyber_config_cloud", SCRIPTS / "kyber_config.py")
kc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kc)

WINDOWS_POINTER = "C:\\Users\\bdegrieck\\.kyber\\kyber"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True) # pragma: allowlist secret
    path.write_text(text, encoding="utf-8")


def make_clone(folder: Path, name: str = "kyber") -> Path:
    write(folder / ".cursor-plugin" / "plugin.json", json.dumps({"name": name, "version": "0.0.1"}))
    return folder


@pytest.fixture
def vm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """A cloud VM: a home folder, an empty workspace, a synced skill folder with a stale pointer."""
    home = tmp_path / "home"
    workspace = tmp_path / "workspace"
    skill = tmp_path / "synced" / "kyber"
    home.mkdir()
    workspace.mkdir()
    write(skill / ".plugin-root", WINDOWS_POINTER + "\n")
    monkeypatch.setenv("KYBER_CLOUD", "1")
    monkeypatch.setenv("KYBER_CONFIG_REPO", "none")
    monkeypatch.setenv("KYBER_HOME", str(home / ".kyber"))
    monkeypatch.setenv("KYBER_WORKSPACE", str(workspace))
    monkeypatch.delenv("KYBER_CLONE", raising=False) # pragma: allowlist secret
    monkeypatch.delenv("KYBER_REPO_URL", raising=False)  # pragma: allowlist secret
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kc, "SKILL_DIR", skill)
    return {"home": home, "workspace": workspace, "skill": skill, "pointer": skill / ".plugin-root", "tmp": tmp_path}


def test_cloud_is_detected_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    assert kc.is_cloud({"KYBER_CLOUD": "1"})
    assert not kc.is_cloud({"KYBER_CLOUD": "0", "CLOUD_AGENT_ALL_SECRET_NAMES": "x"})
    assert kc.is_cloud({"CLOUD_AGENT_INJECTED_SECRET_NAMES": "x"})
    monkeypatch.setattr(kc, "WORKSPACE_REPOS", Path("/nonexistent-workspace"))
    assert not kc.is_cloud({})


def test_a_stale_pointer_off_the_cloud_still_stops_with_a_fix(vm: dict) -> None:
    env = {"KYBER_CLOUD": "0"}
    with pytest.raises(SystemExit) as stop:
        kc.find_plugin_root(vm["pointer"], env=env)
    assert "isn't a Kyber clone" in str(stop.value) and "install-skills" in str(stop.value)


def test_a_valid_pointer_wins_even_on_the_cloud(vm: dict) -> None:
    clone = make_clone(vm["tmp"] / "pointed")
    vm["pointer"].write_text(str(clone), encoding="utf-8")
    assert kc.find_plugin_root(vm["pointer"], env=dict(os.environ)) == clone


def test_the_workspace_checkout_is_used_when_the_pointer_is_stale(vm: dict) -> None:
    make_clone(vm["workspace"] / "other" / "x", name="not-kyber")
    checkout = make_clone(vm["workspace"] / "kyber")
    notes: list[str] = []
    assert kc.find_plugin_root(vm["pointer"], env=dict(os.environ), notes=notes) == checkout
    assert "workspace" in notes[-1] and str(checkout) in notes[-1]


def test_a_checkout_above_the_working_folder_is_used(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    checkout = make_clone(vm["tmp"] / "mine")
    (checkout / "scripts").mkdir()
    monkeypatch.chdir(checkout / "scripts")
    assert kc.find_plugin_root(vm["pointer"], env=dict(os.environ)) == checkout.resolve()


def test_kyber_clone_names_the_checkout_to_use(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    named = make_clone(vm["tmp"] / "named")
    monkeypatch.setenv("KYBER_CLONE", str(named))
    make_clone(vm["workspace"] / "kyber")
    assert kc.find_plugin_root(vm["pointer"], env=dict(os.environ)) == named


def test_an_earlier_bootstrap_clone_is_reused(vm: dict) -> None:
    earlier = make_clone(vm["home"] / ".kyber" / "kyber")
    assert kc.find_plugin_root(vm["pointer"], env=dict(os.environ)) == earlier


def test_with_no_checkout_it_clones_kyber_into_kyber_home(vm: dict, upstream: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv("KYBER_REPO_URL", upstream.as_uri())
    notes: list[str] = []
    root = kc.find_plugin_root(vm["pointer"], env=dict(os.environ), notes=notes)
    assert root == vm["home"] / ".kyber" / "kyber"
    assert (root / ".cursor-plugin" / "plugin.json").is_file() and (root / ".git").exists()
    assert "cloned Kyber into" in notes[-1]
    assert not list((vm["home"] / ".kyber").glob("*.partial"))


def test_a_skill_with_no_pointer_and_no_clone_beside_it_bootstraps_too(vm: dict, upstream: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    vm["pointer"].unlink()
    monkeypatch.setenv("KYBER_REPO_URL", upstream.as_uri())
    root = kc.find_plugin_root(vm["pointer"], env=dict(os.environ))
    assert root == vm["home"] / ".kyber" / "kyber" and kc.is_kyber_clone(root)


def test_a_failed_clone_says_what_to_do(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KYBER_REPO_URL", (vm["tmp"] / "no-such-repo").as_uri())
    with pytest.raises(SystemExit) as stop:
        kc.find_plugin_root(vm["pointer"], env=dict(os.environ))
    message = str(stop.value)
    assert "cloning" in message and "failed" in message
    assert "network" in message and "KYBER_CLONE" in message
    assert not (vm["home"] / ".kyber" / "kyber").exists()
    assert not list((vm["home"] / ".kyber").glob("*.partial"))


def test_missing_git_is_reported_not_raised(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(vm["tmp"] / "empty"))
    with pytest.raises(SystemExit) as stop:
        kc.find_plugin_root(vm["pointer"], env=dict(os.environ))
    assert "git isn't installed" in str(stop.value)


def synced_copy(vm: dict) -> Path:
    """The skills folder as Cloud Agents sync it: every skill, with Ben's Windows `.plugin-root` in kyber."""
    skills = vm["tmp"] / "cursor-skills"
    shutil.copytree(REPO_ROOT / "skills", skills, ignore=shutil.ignore_patterns("__pycache__"))
    (skills / "kyber" / ".plugin-root").write_text(WINDOWS_POINTER + "\n", encoding="utf-8")
    return skills / "kyber" / "scripts" / "kyber_config.py"


def cloud_env(vm: dict, upstream: Path, **extra: str) -> dict:  # noqa: F811
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KYBER_", "CLOUD_AGENT_"))}
    env.update(
        {
            "HOME": str(vm["home"]),
            "KYBER_CLOUD": "1",
            "KYBER_CONFIG_REPO": "none",
            "KYBER_WORKSPACE": str(vm["workspace"]),
            "KYBER_REPO_URL": upstream.as_uri(),
            **extra,
        }
    )
    return env


def test_end_to_end_resolve_from_a_synced_copy(vm: dict, upstream: Path) -> None:  # noqa: F811
    script = synced_copy(vm)
    env = cloud_env(vm, upstream)
    where = capture([sys.executable, str(script), "where"], env=env, cwd=vm["workspace"])
    assert where.returncode == 0, where.stderr
    info = json.loads(where.stdout)
    assert Path(info["root"]) == vm["home"] / ".kyber" / "kyber"
    assert info["cloud"] is True and info["configFound"] is False and info["configs"] == [] and (Path(info["root"]) / "config" / "defaults.json").is_file()  # pragma: allowlist secret
    assert "cloned Kyber" in where.stderr

    resolve = capture([sys.executable, str(script), "resolve"], env=env, cwd=vm["workspace"])
    assert resolve.returncode == 0, resolve.stderr
    assert "checkins: moderate" in resolve.stdout
    assert "cloned Kyber" not in resolve.stderr


def test_end_to_end_a_failed_clone_exits_with_the_fix(vm: dict, upstream: Path) -> None:  # noqa: F811
    script = synced_copy(vm)
    env = cloud_env(vm, upstream, KYBER_REPO_URL=(vm["tmp"] / "nothing").as_uri())
    proc = capture([sys.executable, str(script), "where"], env=env, cwd=vm["workspace"])
    assert proc.returncode != 0
    assert "cloning" in proc.stderr and "KYBER_CLONE" in proc.stderr
    assert "Traceback" not in proc.stderr


def repo_config(workspace: Path, name: str = "app", **config) -> Path:
    path = workspace / name / ".kyber" / "config.json"
    write(path, json.dumps({"schemaVersion": 1, **config}))
    return path


def test_a_repo_config_stands_in_when_there_is_no_personal_one(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    config = repo_config(vm["workspace"], checkins="heavy")
    (config.parents[1] / "src").mkdir()
    monkeypatch.chdir(config.parents[1] / "src")
    root = make_clone(vm["tmp"] / "plugin")
    shutil.copytree(REPO_ROOT / "config", root / "config")
    run = kc.resolve(root, vm["home"] / ".kyber", None)
    assert run["checkins"] == "heavy"
    assert run["sources"]["user"] == str(config.resolve())


def test_the_workspace_scan_finds_a_repo_config_from_outside_the_repo(vm: dict) -> None:
    config = repo_config(vm["workspace"], checkins="none")
    assert kc.find_repo_config() == config


def test_the_repo_config_wins_over_the_personal_one_key_by_key(vm: dict) -> None:
    repo_config(vm["workspace"], checkins="heavy")
    write(vm["home"] / ".kyber" / "config.json", json.dumps({"schemaVersion": 1, "checkins": "none", "handle": "ben"}))
    run = kc.resolve(plugin_with_config(vm), vm["home"] / ".kyber", None)
    assert run["checkins"] == "heavy" and run["handle"] == "ben"
    assert [c["kind"] for c in run["sources"]["configs"]] == ["personal", "repo"]


def test_off_the_cloud_the_workspace_is_not_scanned(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_config(vm["workspace"], checkins="heavy")
    monkeypatch.setenv("KYBER_CLOUD", "0")
    assert kc.find_repo_config() is None


def setup_args(**kw) -> argparse.Namespace:
    base = dict(checkins=None, budget=None, handle=None, layers=None, records=None, role=None, dry_run=False, repo=None)  # pragma: allowlist secret
    return argparse.Namespace(**{**base, **kw})


def plugin_with_config(vm: dict) -> Path:
    root = make_clone(vm["tmp"] / "plugin")
    if not (root / "config").exists():
        shutil.copytree(REPO_ROOT / "config", root / "config")
    return root


def test_setup_on_the_cloud_says_the_config_does_not_persist(vm: dict) -> None:
    root = plugin_with_config(vm)
    result = kc.setup(root, vm["home"] / ".kyber", setup_args(checkins="heavy"), None)
    assert result["persists"] is False  # pragma: allowlist secret
    assert ".kyber/config.json" in result["note"] and "--repo" in result["note"]
    assert (vm["home"] / ".kyber" / "config.json").is_file()


def test_setup_with_repo_writes_the_config_into_the_repo(vm: dict) -> None:
    root = plugin_with_config(vm)
    repo = vm["workspace"] / "app"
    repo.mkdir()
    result = kc.setup(root, vm["home"] / ".kyber", setup_args(checkins="heavy", repo=str(repo)), None)
    assert result["persists"] is True and result["note"] is None  # pragma: allowlist secret
    assert json.loads((repo / ".kyber" / "config.json").read_text(encoding="utf-8")) == {"schemaVersion": 1, "checkins": "heavy"}
    assert not (vm["home"] / ".kyber" / "config.json").exists()


def test_setup_off_the_cloud_persists_and_has_no_note(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KYBER_CLOUD", "0")
    root = plugin_with_config(vm)
    result = kc.setup(root, vm["home"] / ".kyber", setup_args(checkins="heavy"), None)
    assert result["persists"] is True and result["note"] is None  # pragma: allowlist secret


def test_where_lists_the_config_files_in_force(vm: dict) -> None:
    root = plugin_with_config(vm)
    assert kc.where(root, vm["home"] / ".kyber")["configFound"] is False  # pragma: allowlist secret
    repo_config(vm["workspace"], checkins="heavy")
    write(vm["home"] / ".kyber" / "config.json", "{}")
    info = kc.where(root, vm["home"] / ".kyber")
    assert info["configFound"] is True and [c["kind"] for c in info["configs"]] == ["personal", "repo"]  # pragma: allowlist secret


def test_an_unwritable_cloud_home_falls_back_to_a_temp_folder(vm: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KYBER_HOME")
    monkeypatch.setattr(kc.os, "access", lambda *_: False)  # pragma: allowlist secret
    assert kc.kyber_home().name == "kyber-home"
    monkeypatch.setenv("KYBER_CLOUD", "0")
    assert kc.kyber_home().name == ".kyber"


def test_update_does_not_resync_skills_whose_pointer_names_another_machine(vm: dict, upstream: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    spec_i = importlib.util.spec_from_file_location("kyber_install_cloud", SCRIPTS / "kyber_install.py")
    ki = importlib.util.module_from_spec(spec_i)
    sys.modules["kyber_config"] = kc
    spec_i.loader.exec_module(ki)
    monkeypatch.setattr(ki.kc, "POINTER", vm["pointer"])
    clone = vm["tmp"] / "clone"
    git(vm["tmp"], "clone", "-q", str(upstream), str(clone))
    assert ki.copies_point_here(clone) is False  # pragma: allowlist secret
    vm["pointer"].write_text(str(clone), encoding="utf-8")
    assert ki.copies_point_here(clone) is True  # pragma: allowlist secret


@pytest.fixture
def snapshot(tmp_path: Path) -> dict:
    """A Kyber remote at 0.0.1 and an environment snapshot's clone of it, then a release the snapshot doesn't have."""
    remote = make_clone(tmp_path / "remote")
    git(remote, "init", "-q")
    git(remote, "add", "-A")
    git(remote, "commit", "-q", "-m", "0.0.1")
    clone = tmp_path / "workspace-kyber"
    git(tmp_path, "clone", "-q", str(remote), str(clone))
    write(remote / ".cursor-plugin" / "plugin.json", json.dumps({"name": "kyber", "version": "0.0.2"}))
    git(remote, "commit", "-q", "-am", "0.0.2")
    return {"remote": remote, "clone": clone}


def test_a_snapshot_checkout_is_fast_forwarded_to_the_latest_kyber(snapshot: dict) -> None:
    result = kc.refresh_checkout(snapshot["clone"], env={})
    assert result["updated"] is True and (result["fromVersion"], result["toVersion"]) == ("0.0.1", "0.0.2")  # pragma: allowlist secret
    assert kc.plugin_version(snapshot["clone"]) == "0.0.2"
    assert kc.refresh_checkout(snapshot["clone"], env={})["updated"] is False  # pragma: allowlist secret


def test_where_on_the_cloud_refreshes_the_checkout_before_reporting_the_version(vm: dict, snapshot: dict) -> None:
    info = kc.where(snapshot["clone"], vm["home"] / ".kyber")
    assert info["version"] == "0.0.2" and info["refresh"]["updated"] is True  # pragma: allowlist secret


def test_a_checkout_someone_is_working_on_is_left_alone(snapshot: dict) -> None:
    clone = snapshot["clone"]
    write(clone / "notes.md", "wip")
    git(clone, "add", "notes.md")
    assert "local changes" in kc.refresh_checkout(clone, env={})["skipped"]
    git(clone, "checkout", "-q", "-b", "feature")
    assert "not the default branch" in kc.refresh_checkout(clone, env={})["skipped"]
    assert kc.plugin_version(clone) == "0.0.1"


def test_local_commits_or_no_update_keep_the_snapshot_kyber(snapshot: dict) -> None:
    clone = snapshot["clone"]
    assert kc.refresh_checkout(clone, env={"KYBER_NO_UPDATE": "1"}) == {"skipped": "KYBER_NO_UPDATE is set"}
    write(clone / "local.md", "mine")
    git(clone, "add", "local.md")
    git(clone, "commit", "-q", "-m", "local")
    assert "can't fast-forward" in kc.refresh_checkout(clone, env={})["skipped"]
    assert kc.plugin_version(clone) == "0.0.1"


def test_a_plugin_folder_that_is_not_a_git_checkout_is_skipped(tmp_path: Path) -> None:
    assert "not a git checkout" in kc.refresh_checkout(make_clone(tmp_path / "plain"), env={})["skipped"]
