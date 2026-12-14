"""Tests for scripts/install-skills.sh and .ps1: Kyber copied into ~/.cursor/skills with no plugin system."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
INSTALL_PY = REPO_ROOT / "skills" / "kyber" / "scripts" / "kyber_install.py"
spec = importlib.util.spec_from_file_location("kyber_install", INSTALL_PY)
ki = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ki)

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")


def capture(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", **kwargs)


def git(cwd: Path, *args: str) -> str:
    proc = capture(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "init.defaultBranch=main", *args], cwd=cwd)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return proc.stdout.strip()


def tracked_files() -> list[str]:
    out = capture(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=REPO_ROOT).stdout
    return [name for name in out.split("\0") if name and (REPO_ROOT / name).is_file()]


@pytest.fixture(scope="module")
def upstream(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A git repo holding this working tree, so tests run the scripts as they are, committed or not."""
    repo = tmp_path_factory.mktemp("upstream")
    for name in tracked_files():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
        shutil.copy2(REPO_ROOT / name, target)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "kyber")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


@pytest.fixture
def clone(tmp_path: Path, upstream: Path) -> Path:
    target = tmp_path / "work" / "kyber"
    target.parent.mkdir()
    git(tmp_path, "clone", "-q", str(upstream), str(target))
    return target


def env_for(home: Path, **extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("KYBER_")}
    env.update({"HOME": str(home), "USERPROFILE": str(home), "KYBER_CLOUD": "0", **extra})
    return env


def installers() -> list:
    found = []
    if shutil.which("bash"):
        found.append(pytest.param(lambda clone: ["bash", str(clone / "scripts" / "install-skills.sh")], "--rule-repo", id="sh"))
    pwsh = shutil.which("pwsh")
    found.append(
        pytest.param(
            lambda clone: [pwsh or "pwsh", "-NoProfile", "-File", str(clone / "scripts" / "install-skills.ps1")],
            "-RuleRepo",
            id="ps1",
            marks=pytest.mark.skipif(pwsh is None, reason="needs pwsh"),
        )
    )
    return found


def skills_in(clone: Path) -> set[str]:
    return {p.parent.name for p in (clone / "skills").glob("*/SKILL.md")}


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_copies_every_skill_and_points_the_router_at_the_clone(command, rule_flag, clone: Path, home: Path, tmp_path: Path) -> None:
    repo = tmp_path / "some-repo"
    repo.mkdir()
    proc = capture([*command(clone), rule_flag, str(repo)], env=env_for(home))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    skills = home / ".cursor" / "skills"
    assert {p.name for p in skills.iterdir()} == skills_in(clone)
    assert (skills / "kyber" / "SKILL.md").read_bytes() == (clone / "skills" / "kyber" / "SKILL.md").read_bytes()
    assert (skills / "kyber" / "playbooks" / "retro" / "PLAYBOOK.md").is_file()
    assert (skills / "tdd" / ".kyber-managed").read_text().startswith("kyber ")
    for name in ("kyber", "kyber-help"):
        assert Path((skills / name / ".plugin-root").read_text(encoding="utf-8").strip()).resolve() == clone.resolve()
    assert not (skills / "tdd" / ".plugin-root").exists()
    assert (repo / ".cursor" / "rules" / "kyber-start.mdc").read_bytes() == (clone / "rules" / "kyber-start.mdc").read_bytes()
    assert json.loads((home / ".kyber" / "config.json").read_bytes()) == {"schemaVersion": 1}
    assert "/kyber setup" in proc.stdout


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_copied_scripts_find_the_clone_through_the_pointer(command, rule_flag, clone: Path, home: Path) -> None:
    assert capture(command(clone), env=env_for(home)).returncode == 0
    copy_scripts = home / ".cursor" / "skills" / "kyber" / "scripts"
    probe = "import kyber_config as kc; print(kc.PLUGIN_ROOT)"
    proc = capture([sys.executable, "-c", probe], cwd=copy_scripts, env={**env_for(home), "PYTHONPATH": str(copy_scripts)})
    assert proc.returncode == 0, proc.stderr
    assert Path(proc.stdout.strip()).resolve() == clone.resolve()

    resolved = capture(
        [sys.executable, str(copy_scripts / "kyber_config.py"), "resolve", "--format", "json"], env=env_for(home)
    )
    assert resolved.returncode == 0, resolved.stdout + resolved.stderr
    assert str(clone) in resolved.stdout or "extensions" in resolved.stdout


def test_a_stale_pointer_stops_the_scripts_with_a_fix(clone: Path, home: Path) -> None:
    command = ["bash", str(clone / "scripts" / "install-skills.sh")]
    assert capture(command, env=env_for(home)).returncode == 0
    shutil.rmtree(clone)
    script = home / ".cursor" / "skills" / "kyber" / "scripts" / "kyber_config.py"
    proc = capture([sys.executable, str(script), "resolve"], env=env_for(home))
    assert proc.returncode != 0
    assert "isn't a Kyber clone" in proc.stderr and "install-skills" in proc.stderr


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_a_rerun_keeps_the_config_repo_file_and_the_env_var_sets_it(command, rule_flag, clone: Path, home: Path) -> None:
    marker = home / ".cursor" / "skills" / "kyber" / ".config-repo"
    assert capture(command(clone), env=env_for(home)).returncode == 0
    assert not marker.exists()
    marker.write_text("ben/kyber-config\n")
    assert capture([*command(clone), *(["-NoPull"] if rule_flag == "-RuleRepo" else ["--no-pull"])], env=env_for(home)).returncode == 0
    assert marker.read_text().strip() == "ben/kyber-config"
    assert capture(command(clone), env=env_for(home, KYBER_CONFIG_REPO="someone/else", KYBER_NO_PULL="1")).returncode == 0
    assert marker.read_text().strip() == "someone/else"


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_keeps_your_own_skills_and_drops_ones_kyber_stopped_shipping(command, rule_flag, clone: Path, home: Path) -> None:
    skills = home / ".cursor" / "skills"
    (skills / "tdd").mkdir(parents=True)  # pragma: allowlist secret
    (skills / "tdd" / "SKILL.md").write_text("mine\n")
    (skills / "old-kyber-skill").mkdir()
    (skills / "old-kyber-skill" / ".kyber-managed").write_text("kyber 0.1.0 abc\n")
    (skills / "unrelated").mkdir()
    (skills / "unrelated" / "SKILL.md").write_text("keep\n")

    proc = capture(command(clone), env=env_for(home, KYBER_NO_PULL="1"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (skills / "tdd" / "SKILL.md").read_text() == "mine\n"
    assert "skipped tdd" in proc.stdout + proc.stderr
    assert not (skills / "old-kyber-skill").exists()
    assert (skills / "unrelated" / "SKILL.md").read_text() == "keep\n"

    forced = capture(command(clone), env=env_for(home, KYBER_NO_PULL="1", KYBER_FORCE="1"))
    assert forced.returncode == 0, forced.stdout + forced.stderr
    assert (skills / "tdd" / "SKILL.md").read_bytes() == (clone / "skills" / "tdd" / "SKILL.md").read_bytes()


def test_refuses_to_run_when_the_router_itself_would_be_skipped(clone: Path, home: Path) -> None:
    skills = home / ".cursor" / "skills"
    (skills / "kyber").mkdir(parents=True)  # pragma: allowlist secret
    (skills / "kyber" / "SKILL.md").write_text("someone else's\n")
    proc = capture(["bash", str(clone / "scripts" / "install-skills.sh")], env=env_for(home, KYBER_NO_PULL="1"))
    assert proc.returncode != 0
    assert "kyber skill itself was skipped" in proc.stdout + proc.stderr


def test_one_liner_style_run_clones_into_the_kyber_folder(upstream: Path, home: Path) -> None:
    script = (REPO_ROOT / "scripts" / "install-skills.sh").read_text(encoding="utf-8")
    proc = capture(["bash"], input=script, env=env_for(home, KYBER_REPO_URL=str(upstream)))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (home / ".kyber" / "kyber" / ".git").is_dir()
    pointer = (home / ".cursor" / "skills" / "kyber" / ".plugin-root").read_text().strip()
    assert Path(pointer).resolve() == (home / ".kyber" / "kyber").resolve()


def test_update_from_the_copied_scripts_pulls_and_resyncs(upstream: Path, clone: Path, home: Path) -> None:
    assert capture(["bash", str(clone / "scripts" / "install-skills.sh")], env=env_for(home)).returncode == 0
    marker = "A line the next release adds.\n"
    skill = upstream / "skills" / "tdd" / "SKILL.md"
    skill.write_text(skill.read_text(encoding="utf-8") + marker, encoding="utf-8")
    git(upstream, "commit", "-q", "-am", "next release")
    try:
        copied = home / ".cursor" / "skills" / "kyber" / "scripts" / "kyber_install.py"
        proc = capture([sys.executable, str(copied), "update"], env=env_for(home))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        result = json.loads(proc.stdout)
        assert result["changed"]
        assert result["copiedSkills"]
        assert Path(result["folder"]).resolve() == clone.resolve()
        assert (home / ".cursor" / "skills" / "tdd" / "SKILL.md").read_text(encoding="utf-8").endswith(marker)
    finally:
        git(upstream, "reset", "-q", "--hard", "HEAD~1")


def test_update_in_a_plugin_clone_does_not_resync(upstream: Path, clone: Path, home: Path) -> None:
    proc = capture([sys.executable, str(clone / "skills" / "kyber" / "scripts" / "kyber_install.py"), "update"], env=env_for(home))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    result = json.loads(proc.stdout)
    assert not result["copiedSkills"] and result["resync"] is None
    assert not (home / ".cursor").exists()


def test_resync_command_per_platform(tmp_path: Path) -> None:
    unix = ki.resync_command(tmp_path, windows=False)  # pragma: allowlist secret
    assert unix[0] == "bash" and unix[1].endswith("install-skills.sh") and unix[-1] == "--no-pull"
    win = ki.resync_command(tmp_path, windows=True)  # pragma: allowlist secret
    assert win[-2].endswith("install-skills.ps1") and win[-1] == "-NoPull" and "Bypass" in win


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_ends_with_a_check_of_what_cursor_reads(command, rule_flag, clone: Path, home: Path) -> None:
    proc = capture(command(clone), env=env_for(home))
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert f"Checked {len(skills_in(clone))} skills" in output and ": 0 problems" in output
    assert "NEW chat" in output and str(home / ".cursor" / "skills") in output


@pytest.mark.parametrize(("command", "rule_flag"), installers())
def test_check_mode_reports_a_skill_cursor_could_not_read(command, rule_flag, clone: Path, home: Path) -> None:
    assert capture(command(clone), env=env_for(home)).returncode == 0
    skills = home / ".cursor" / "skills"
    (skills / "tdd" / "SKILL.md").write_text("no frontmatter here\n", encoding="utf-8")
    skill = skills / "code-review" / "SKILL.md"
    skill.write_text(skill.read_text(encoding="utf-8").replace("name: code-review", "name: code_review", 1), encoding="utf-8")
    (skills / "grilling" / "SKILL.md").unlink()

    before = (skills / "kyber" / ".kyber-managed").read_text()
    proc = capture([*command(clone), *(["-Check"] if rule_flag == "-RuleRepo" else ["--check"])], env=env_for(home))
    output = proc.stdout + proc.stderr
    assert proc.returncode == 0, output
    assert "tdd: SKILL.md has no frontmatter" in output
    assert "code-review: frontmatter name doesn't match the folder" in output
    assert "grilling:" in output and "is missing" in output
    assert ": 3 problems" in output
    assert (skills / "kyber" / ".kyber-managed").read_text() == before
    assert not (skills / "grilling" / "SKILL.md").exists()
