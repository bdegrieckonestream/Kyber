"""Tests for skills/kyber/scripts/kyber_install.py and scripts/install.sh / install.ps1, against local git repos."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPT = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_install.py"
spec = importlib.util.spec_from_file_location("kyber_install", SCRIPT)
ki = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ki)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
    path.write_text(text, encoding="utf-8")


def capture(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", **kwargs)


def git(cwd: Path, *args: str) -> str:
    proc = capture(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main", *args], cwd=cwd)
    proc.check_returncode()
    return proc.stdout.strip()


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def set_version(repo: Path, version: str) -> None:
    write(repo / ".cursor-plugin" / "plugin.json", json.dumps({"name": "kyber", "version": version}))


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("USERPROFILE", str(folder))
    monkeypatch.setenv("KYBER_HOME", str(folder / ".kyber"))
    return folder


@pytest.fixture
def upstream(tmp_path: Path) -> Path:
    """A minimal Kyber plugin repo to clone from."""
    repo = tmp_path / "upstream"
    shutil.copytree(REPO_ROOT / "config", repo / "config")
    write(repo / "skills" / "poteto-mode" / "SKILL.md", "---\nname: poteto-mode\n---\n")
    set_version(repo, "0.6.0")
    git(repo, "init", "-q")
    commit_all(repo, "kyber 0.6.0")
    return repo


@pytest.fixture
def installed(tmp_path: Path, upstream: Path) -> Path:
    git(tmp_path, "clone", "-q", str(upstream), "installed")
    return tmp_path / "installed"


def make_layer(repo: Path, name: str = "team", link_script: str | None = None) -> Path:
    write(repo / "kyber-layer.json", json.dumps({"layerVersion": 1, "name": name, "kyber": ">=0.6.0 <1.0.0"}))
    write(repo / "extensions" / "poteto-mode" / "SKILL.md", "team rules\n")
    if link_script is not None:
        write(repo / "scripts" / "link_checkout.py", link_script)
    git(repo, "init", "-q")
    commit_all(repo, "layer")
    return repo


RECORD_ARGS = "import pathlib, sys\npathlib.Path('linked.txt').write_text(' '.join(sys.argv[1:]) or '-')\n"


# --- update ---


def test_update_reports_old_and_new_version(upstream: Path, installed: Path) -> None:
    set_version(upstream, "0.7.0")
    commit_all(upstream, "kyber 0.7.0")
    result = ki.update(installed)
    assert (result["old"], result["new"]) == ("0.6.0", "0.7.0")
    assert result["changed"]
    assert result["newCommit"] == git(upstream, "rev-parse", "HEAD")


def test_update_with_nothing_new(installed: Path) -> None:
    result = ki.update(installed)
    assert (result["old"], result["new"]) == ("0.6.0", "0.6.0")
    assert not result["changed"]


def test_update_refuses_a_folder_that_is_not_a_clone(tmp_path: Path) -> None:
    set_version(tmp_path / "plain", "0.6.0")
    with pytest.raises(ki.InstallError, match="not a git clone"):
        ki.update(tmp_path / "plain")


def test_update_cli_prints_json(upstream: Path, installed: Path, capsys: pytest.CaptureFixture) -> None:
    set_version(upstream, "0.6.1")
    commit_all(upstream, "kyber 0.6.1")
    assert ki.main(["--root", str(installed), "update"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["old"], out["new"]) == ("0.6.0", "0.6.1")


# --- add-layer ---


def test_parse_source() -> None:
    assert ki.parse_source("bdegrieckonestream/Kyber-OneStream") == (
        "github", "bdegrieckonestream/Kyber-OneStream", "Kyber-OneStream",
    )
    assert ki.parse_source("https://github.com/o/team-layer.git")[::2] == ("url", "team-layer")
    assert ki.parse_source("git@github.com:o/team-layer.git")[::2] == ("url", "team-layer")
    with pytest.raises(ki.InstallError):
        ki.parse_source("not a repo")


def test_add_layer_clones_links_and_configures(tmp_path: Path, home: Path, installed: Path) -> None:
    layer_repo = make_layer(tmp_path / "Team-Layer", link_script=RECORD_ARGS)
    result = ki.add_layer(installed, home / ".kyber", f"file://{layer_repo}", None, "/path/to/checkout")

    clone = home / ".kyber" / "layers" / "Team-Layer"
    assert result["action"] == "cloned"
    assert result["layer"] == "team"
    assert (clone / "linked.txt").read_text() == "/path/to/checkout"
    config = json.loads((home / ".kyber" / "config.json").read_text())
    assert config["layers"] == ["~/.kyber/layers/Team-Layer"]
    assert result["written"] == str(home / ".kyber" / "config.json")


def test_add_layer_again_pulls_and_keeps_one_entry(tmp_path: Path, home: Path, installed: Path) -> None:
    layer_repo = make_layer(tmp_path / "Team-Layer")
    ki.add_layer(installed, home / ".kyber", f"file://{layer_repo}", None, None)
    write(layer_repo / "extensions" / "tdd" / "SKILL.md", "more\n")
    commit_all(layer_repo, "more")
    result = ki.add_layer(installed, home / ".kyber", f"file://{layer_repo}", None, None)

    assert result["action"] == "pulled"
    assert (home / ".kyber" / "layers" / "Team-Layer" / "extensions" / "tdd" / "SKILL.md").is_file()
    assert json.loads((home / ".kyber" / "config.json").read_text())["layers"] == ["~/.kyber/layers/Team-Layer"]


def test_add_layer_appends_after_existing_layers(tmp_path: Path, home: Path, installed: Path) -> None:
    first = make_layer(tmp_path / "first", name="first")
    write(home / ".kyber" / "config.json", json.dumps({"schemaVersion": 1, "layers": [str(first)], "checkins": "heavy"}))
    second = make_layer(tmp_path / "second", name="second")
    ki.add_layer(installed, home / ".kyber", str(second), None, None)

    config = json.loads((home / ".kyber" / "config.json").read_text())
    assert config["layers"] == [str(first), str(second)]
    assert config["checkins"] == "heavy"


def test_add_layer_link_failure_writes_nothing(tmp_path: Path, home: Path, installed: Path) -> None:
    layer_repo = make_layer(tmp_path / "team", link_script="import sys\nsys.exit('no checkout found')\n")
    with pytest.raises(ki.InstallError, match=r"no checkout found(.|\n)*--link"):
        ki.add_layer(installed, home / ".kyber", str(layer_repo), None, None)
    assert not (home / ".kyber" / "config.json").exists()


def test_add_layer_refuses_a_repo_without_a_layer(tmp_path: Path, home: Path, installed: Path) -> None:
    write(tmp_path / "plain" / "README.md", "hi\n")
    with pytest.raises(ki.InstallError, match="isn't a Kyber layer"):
        ki.add_layer(installed, home / ".kyber", str(tmp_path / "plain"), None, None)


def test_add_layer_refuses_an_invalid_layer(tmp_path: Path, home: Path, installed: Path) -> None:
    repo = tmp_path / "bad"
    write(repo / "kyber-layer.json", json.dumps({"layerVersion": 1, "name": "bad", "unknown": 1}))
    with pytest.raises(ki.InstallError, match="doesn't load"):
        ki.add_layer(installed, home / ".kyber", str(repo), None, None)
    assert not (home / ".kyber" / "config.json").exists()


# --- install scripts ---


def shells() -> list:
    found = []
    if shutil.which("bash"):
        found.append(pytest.param(["bash", str(REPO_ROOT / "scripts" / "install.sh")], id="install.sh"))
    pwsh = shutil.which("pwsh")
    found.append(
        pytest.param(
            [pwsh or "pwsh", "-NoProfile", "-File", str(REPO_ROOT / "scripts" / "install.ps1")],
            id="install.ps1",
            marks=pytest.mark.skipif(pwsh is None, reason="needs pwsh"),
        )
    )
    return found


def install(cmd: list[str], home: Path, upstream: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "KYBER_REPO_URL": str(upstream)}
    env.pop("KYBER_HOME", None)
    return capture(cmd, env=env)


@pytest.mark.parametrize("cmd", shells())
def test_install_script_clones_and_creates_config(cmd: list[str], home: Path, upstream: Path) -> None:
    proc = install(cmd, home, upstream)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    target = home / ".cursor" / "plugins" / "local" / "kyber"
    assert (target / ".git").is_dir()
    assert json.loads((home / ".kyber" / "config.json").read_bytes()) == {"schemaVersion": 1}
    assert "can't tell whether pstack is installed" in proc.stdout + proc.stderr
    assert "/kyber setup" in proc.stdout


@pytest.mark.parametrize("cmd", shells())
def test_install_script_updates_and_warns_about_pstack(cmd: list[str], home: Path, upstream: Path) -> None:
    assert install(cmd, home, upstream).returncode == 0
    write(home / ".kyber" / "config.json", '{"schemaVersion": 1, "checkins": "none"}')
    pstack = home / ".cursor" / "plugins" / "cache" / "cursor-public" / "123" / "abc" / ".cursor-plugin" / "plugin.json"
    write(pstack, '{"name": "pstack", "version": "1.0.0"}')
    set_version(upstream, "0.7.0")
    commit_all(upstream, "kyber 0.7.0")

    proc = install(cmd, home, upstream)
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert "0.6.0 -> 0.7.0" in output
    assert "pstack" in output and str(pstack.parent.parent) in output
    assert json.loads((home / ".kyber" / "config.json").read_text())["checkins"] == "none"


@pytest.mark.parametrize("cmd", shells())
def test_install_script_refuses_a_folder_that_is_not_a_clone(cmd: list[str], home: Path, upstream: Path) -> None:
    write(home / ".cursor" / "plugins" / "local" / "kyber" / "stray.txt", "x\n")
    proc = install(cmd, home, upstream)
    assert proc.returncode != 0
    assert "not a git clone" in proc.stdout + proc.stderr
