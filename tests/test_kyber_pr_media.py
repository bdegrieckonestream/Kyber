"""Tests for skills/kyber/scripts/kyber_pr_media.py, which puts screenshots and videos in a PR as media GitHub renders
inline (user-attachments when gh is a user, else SHA-pinned files on an orphan media branch) and keeps cursor.com
links out of PR text; and for the playbooks and skills that send PR media through it."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPTS = REPO_ROOT / "skills" / "kyber" / "scripts"
spec = importlib.util.spec_from_file_location("kyber_pr_media", SCRIPTS / "kyber_pr_media.py")
pmd = importlib.util.module_from_spec(spec)
sys.modules["kyber_pr_media"] = pmd
spec.loader.exec_module(pmd)

SLUG = "acme/app"
SHA = "65700fa6386a889a413a02f1741ead1b67f82e51"
FOOTER = (
    "<!-- CURSOR_AGENT_PR_BODY_BEGIN -->\nFixes the legend.\n\n![legend](https://github.com/acme/app/blob/" + SHA + "/k/a.png?raw=true)\n"  # pragma: allowlist secret
    "<!-- CURSOR_AGENT_PR_BODY_END -->\n\n"
    '<div><a href="https://cursor.com/agents/bc-1?cursor_ref=pr_footer"><picture><source srcset="https://cursor.com/assets/images/open-in-web-dark.png">'
    '<img alt="Open in Web" src="https://cursor.com/assets/images/open-in-web-dark.png"></picture></a>&nbsp;'
    '<a href="https://cursor.com/background-agent?bcId=bc-1"><img alt="Open in Cursor" src="https://cursor.com/assets/images/open-in-cursor-dark.png"></a>&nbsp;</div>\n'
)


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()  # pragma: allowlist secret


@pytest.fixture
def remote(tmp_path) -> Path:
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--quiet", "--bare", str(bare)], check=True)  # pragma: allowlist secret
    return bare


@pytest.fixture
def media(tmp_path) -> dict[str, Path]:
    folder = tmp_path / "evidence"
    folder.mkdir()
    files = {"png": folder / "C1-legend-pr.png", "webm": folder / "c1-one-line-pr.webm"}
    files["png"].write_bytes(b"\x89PNG fake image")
    files["webm"].write_bytes(b"fake webm video")
    return files


class FakeEncoder(pmd.Encoder):
    def __init__(self, mp4_ok: bool = True):  # pragma: allowlist secret
        self.mp4_ok, self.calls = mp4_ok, []

    def gif(self, source, target, max_bytes):
        self.calls.append(("gif", source.name, max_bytes))
        target.write_bytes(b"GIF89a " + source.read_bytes())
        return target

    def mp4(self, source, target):
        self.calls.append(("mp4", source.name))
        if not self.mp4_ok:
            return None
        target.write_bytes(b"mp4 " + source.read_bytes())
        return target


class FakeForge(pmd.MediaForge):
    def __init__(self, who="user ben", version=(2, 105, 0), body="", html="", writable=True):  # pragma: allowlist secret
        self.who, self.version, self.body, self.html, self.writable = who, version, body, html, writable
        self.edits: list[str] = []

    def identity(self):
        return self.who

    def gh_version(self):
        return self.version

    def permissions(self, slug):
        return {"pull": True, "push": self.writable}  # pragma: allowlist secret

    def text(self, slug, pr, comment):
        return self.body, self.html

    def edit_body(self, slug, pr, body_file):
        self.body = Path(body_file).read_text()
        self.edits.append(self.body)


def run_main(argv, capsys, **kw) -> tuple[int, dict]:
    code = pmd.main(argv, **kw)
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.strip() else {})


# mode


@pytest.mark.parametrize(
    ("who", "version", "expected"),
    [
        ("user ben", (2, 105, 0), "attach"),
        ("user ben", (2, 45, 0), "branch"),
        ("a GitHub App installation token (the Cursor GitHub App on a cloud VM)", (2, 105, 0), "branch"),
        ("user cursor", (2, 105, 0), "branch"),
        ("bot dependabot[bot]", (2, 105, 0), "branch"),
    ],
)
def test_mode_attaches_only_as_a_user_on_a_gh_with_attach(who, version, expected):
    code, report = pmd.mode(FakeForge(who=who, version=version), SLUG)
    assert code == 0 and report["mode"] == expected
    if expected == "branch":
        assert "kyber-media" in report["why"]


# publish


def test_publish_pins_every_url_to_the_media_commit_on_an_orphan_branch(tmp_path, remote, media):
    out = tmp_path / "media.md"
    store = pmd.GitBranchStore(str(remote))
    code, report = pmd.publish(store, FakeEncoder(), SLUG, "AIENG 12/pr 7", [(media["png"], "C1 legend"), (media["webm"], "C1 walk")], out, 5)
    assert code == 0
    commit = report["commit"]
    assert git(remote, "rev-parse", "refs/heads/kyber-media") == commit
    assert git(remote, "rev-list", "--parents", "-n", "1", commit) == commit
    assert sorted(git(remote, "ls-tree", "-r", "--name-only", commit).splitlines()) == [
        "AIENG-12-pr-7/C1-legend-pr.png", "AIENG-12-pr-7/c1-one-line-pr.gif", "AIENG-12-pr-7/c1-one-line-pr.mp4", "README.md"]
    text = out.read_text()
    assert text == (
        f"![C1 legend](https://github.com/acme/app/blob/{commit}/AIENG-12-pr-7/C1-legend-pr.png?raw=true)\n\n"  # pragma: allowlist secret
        f"![C1 walk](https://github.com/acme/app/blob/{commit}/AIENG-12-pr-7/c1-one-line-pr.gif?raw=true)\n\n"  # pragma: allowlist secret
        f"[C1 walk: full video (MP4)](https://github.com/acme/app/blob/{commit}/AIENG-12-pr-7/c1-one-line-pr.mp4?raw=true)\n"  # pragma: allowlist secret
    )
    assert "cursor" not in text and "/opt/" not in text and "](./" not in text


def test_a_second_publish_builds_on_the_branch_and_a_repeat_changes_nothing(tmp_path, remote, media):
    store = pmd.GitBranchStore(str(remote))
    first = pmd.publish(store, FakeEncoder(), SLUG, "pr-1", [(media["png"], "a")], tmp_path / "1.md", 5)[1]["commit"]
    second = pmd.publish(store, FakeEncoder(), SLUG, "pr-2", [(media["png"], "a")], tmp_path / "2.md", 5)[1]["commit"]
    again = pmd.publish(store, FakeEncoder(), SLUG, "pr-2", [(media["png"], "a")], tmp_path / "3.md", 5)[1]["commit"]
    assert git(remote, "rev-parse", f"{second}^") == first
    assert again == second
    assert "pr-1/C1-legend-pr.png" in git(remote, "ls-tree", "-r", "--name-only", second)


def test_publish_retries_when_another_run_pushed_first(tmp_path, remote, media):
    other = pmd.GitBranchStore(str(remote))
    racer = {"done": False}  # pragma: allowlist secret

    class RacingStore(pmd.GitBranchStore):
        def _tip(self, repo):
            tip = super()._tip(repo)
            if not racer["done"]:
                racer["done"] = True  # pragma: allowlist secret
                pmd.publish(other, FakeEncoder(), SLUG, "other-run", [(media["png"], "a")], tmp_path / "o.md", 5)
            return tip

    commit = pmd.publish(RacingStore(str(remote)), FakeEncoder(), SLUG, "pr-9", [(media["webm"], "w")], tmp_path / "m.md", 5)[1]["commit"]
    names = git(remote, "ls-tree", "-r", "--name-only", commit)
    assert "other-run/C1-legend-pr.png" in names and "pr-9/c1-one-line-pr.gif" in names


def test_publish_leaves_the_working_checkout_alone(tmp_path, remote, media, monkeypatch):
    work = tmp_path / "work"
    subprocess.run(["git", "init", "--quiet", str(work)], check=True)  # pragma: allowlist secret
    monkeypatch.chdir(work)
    pmd.publish(pmd.GitBranchStore(str(remote)), FakeEncoder(), SLUG, "pr-1", [(media["png"], "a")], tmp_path / "m.md", 5)
    assert git(work, "status", "--porcelain") == "" and git(work, "branch", "--list") == ""


def test_a_video_without_an_mp4_encode_links_the_original(tmp_path, remote, media):
    report = pmd.publish(pmd.GitBranchStore(str(remote)), FakeEncoder(mp4_ok=False), SLUG, "pr-1", [(media["webm"], "w")], tmp_path / "m.md", 2)[1]  # pragma: allowlist secret
    assert report["media"][0]["link_path"] == "pr-1/c1-one-line-pr.webm"
    assert "full video" in (tmp_path / "m.md").read_text()


def test_a_push_the_remote_refuses_fails_with_gits_reason(tmp_path, media):
    store = pmd.GitBranchStore(str(tmp_path / "missing.git"), attempts=1)
    with pytest.raises(pmd.ForgeError, match="git fetch kyber-media failed"):
        pmd.publish(store, FakeEncoder(), SLUG, "pr-1", [(media["png"], "a")], tmp_path / "m.md", 5)


def test_publish_cli_checks_its_inputs(tmp_path, media, capsys):
    assert pmd.main(["publish", "--repo", "not-a-slug", "--key", "k", "--out", str(tmp_path / "m.md"), str(media["png"])]) == 2
    assert pmd.main(["publish", "--repo", SLUG, "--key", "k", "--out", str(tmp_path / "m.md"), str(tmp_path / "nope.png")]) == 2
    trace = tmp_path / "trace.zip"
    trace.write_bytes(b"cookie")
    assert pmd.main(["publish", "--repo", SLUG, "--key", "k", "--out", str(tmp_path / "m.md"), str(trace)]) == 2
    assert pmd.main(["publish", "--repo", SLUG, "--key", "/", "--out", str(tmp_path / "m.md"), str(media["png"])], store=object(), encoder=FakeEncoder()) == 2
    assert "FAIL" in capsys.readouterr().err


def test_publish_cli_takes_alt_text_after_a_hash_like_gh_attach(tmp_path, remote, media, capsys):
    code, report = run_main(["publish", "--repo", SLUG, "--key", "pr-3", "--remote", str(remote), "--out", str(tmp_path / "m.md"),
                             f"{media['png']}#C1 legend, PR build", str(media["webm"])], capsys, encoder=FakeEncoder())
    assert code == 0 and [m["alt"] for m in report["media"]] == ["C1 legend, PR build", "c1 one line pr"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_ffmpeg_turns_a_clip_into_a_gif_under_the_limit_and_an_h264_mp4(tmp_path):
    clip = tmp_path / "c1.webm"
    made = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=640x400:rate=10", "-t", "2",
                           "-c:v", "libvpx", str(clip)], capture_output=True)  # pragma: allowlist secret
    if made.returncode:
        pytest.skip("this ffmpeg can't write webm")
    encoder = pmd.FfmpegEncoder()
    gif = encoder.gif(clip, tmp_path / "c1.gif", 5 * 1024 * 1024)
    assert gif.read_bytes()[:6] in (b"GIF87a", b"GIF89a")
    small = encoder.gif(clip, tmp_path / "small.gif", 1)
    assert small.stat().st_size < gif.stat().st_size
    mp4 = encoder.mp4(clip, tmp_path / "c1.mp4")
    assert mp4 is None or mp4.read_bytes()[4:8] == b"ftyp"


def test_no_ffmpeg_says_so(tmp_path, monkeypatch):
    monkeypatch.delenv("KYBER_FFMPEG", raising=False)  # pragma: allowlist secret
    monkeypatch.setattr(pmd.shutil, "which", lambda name: None)
    with pytest.raises(pmd.ForgeError, match="ffmpeg is not on PATH"):
        pmd.FfmpegEncoder().gif(tmp_path / "c.webm", tmp_path / "c.gif", 1)


# check


def test_check_passes_pinned_media_that_rendered():
    body = f"![a](https://github.com/acme/app/blob/{SHA}/k/a.png?raw=true)\n![b](https://github.com/acme/app/blob/{SHA}/k/b.gif?raw=true)"  # pragma: allowlist secret
    code, report = pmd.check(FakeForge(body=body, html='<img src="x"><img src="y">'), SLUG, 7, None, 2)
    assert code == 0 and report["findings"] == [] and report["images"] == 2


@pytest.mark.parametrize(
    ("body", "needle"),
    [
        ("![a](https://cursor.com/agents/bc-1/artifacts?path=/opt/cursor/artifacts/a.png)", "cursor.com"),
        ("[Try Live](https://cursor.com/agents/bc-1#desktop)", "cursor.com"),
        ("![a](/opt/cursor/artifacts/a.png)", "/opt/cursor"),
        ("![a](./clips/c1.webm)", "](./"),
        ("[clip](https://example.test/view#file=c1.mp4)", "#file="),
        ("![a](https://github.com/acme/app/blob/kyber-media/k/a.png?raw=true)", "moving ref"),  # pragma: allowlist secret
        ("![a](https://github.com/acme/app/raw/main/k/a.png)", "moving ref"),
    ],
)
def test_check_names_what_a_reviewer_cant_open(body, needle):
    code, report = pmd.check(FakeForge(body=body, html="<img>"), SLUG, 7, None, 0)
    assert code == 1 and any(needle in finding for finding in report["findings"])


def test_check_counts_rendered_images_and_flags_the_cursor_footer(capsys):
    code, report = run_main(["check", "--repo", SLUG, "--pr", "7", "--images", "3"], capsys, forge=FakeForge(body=FOOTER, html="<img>"))
    assert code == 1
    assert any("cursor.com" in f for f in report["findings"]) and any("1 rendered <img> where 3" in f for f in report["findings"])


# clean-body


def test_strip_cursor_drops_the_pr_tool_footer_markers_and_agent_links_only():
    body = FOOTER.replace("Fixes the legend.", "Fixes the legend. Watch it [Try Live](https://cursor.com/agents/bc-1#desktop) here.")
    cleaned = pmd.strip_cursor(body)
    assert "cursor" not in cleaned.lower() and "CURSOR_AGENT" not in cleaned and "<div>" not in cleaned
    assert cleaned == f"Fixes the legend. Watch it  here.\n\n![legend](https://github.com/acme/app/blob/{SHA}/k/a.png?raw=true)\n"  # pragma: allowlist secret


def test_clean_body_edits_when_gh_may_write(tmp_path):
    forge = FakeForge(body=FOOTER)
    code, report = pmd.clean_body(forge, SLUG, 7, tmp_path / "body.md", apply=True)  # pragma: allowlist secret
    assert code == 0 and report["applied"] and len(forge.edits) == 1 and "cursor.com" not in forge.body


def test_clean_body_with_a_read_only_gh_writes_nothing_and_hands_over_the_command(tmp_path):
    forge = FakeForge(body=FOOTER, writable=False)  # pragma: allowlist secret
    code, report = pmd.clean_body(forge, SLUG, 7, tmp_path / "body.md", apply=True)  # pragma: allowlist secret
    assert code == 3 and forge.edits == [] and report["command"] == f"gh pr edit 7 --repo {SLUG} --body-file {tmp_path / 'body.md'}"
    assert "cursor.com" not in (tmp_path / "body.md").read_text()


def test_clean_body_leaves_a_clean_body_alone(tmp_path):
    forge = FakeForge(body="Already clean.\n")
    code, report = pmd.clean_body(forge, SLUG, 7, tmp_path / "body.md", apply=True)  # pragma: allowlist secret
    assert code == 0 and not report["changed"] and forge.edits == []


# the guidance that sends PR media through the script


def text_of(*parts: str) -> str:
    return (REPO_ROOT.joinpath(*parts)).read_text(encoding="utf-8")


def test_open_pr_publishes_media_on_github_and_never_through_cursor():
    step = text_of("skills", "kyber", "playbooks", "open-pr", "PLAYBOOK.md")
    for needle in ("kyber_pr_media.py mode", "kyber_pr_media.py publish", "kyber_pr_media.py check", "kyber_pr_media.py clean-body", "/opt/cursor/artifacts", "Try Live"):
        assert needle in step
    assert "don't invent another host" not in step


def test_ui_skills_and_fix_bug_point_at_open_pr_media_and_drop_the_hand_off():
    procedure = text_of("skills", "os-test-ui", "references", "procedure.md")
    skill = text_of("skills", "os-test-ui", "SKILL.md")
    repro = text_of("skills", "os-bug-repro", "SKILL.md")
    fix_bug = text_of("skills", "kyber", "playbooks", "fix-bug", "PLAYBOOK.md")
    assert "kyber_pr_media.py publish" in procedure and "kyber_pr_media.py publish" in skill
    assert "never use the run's PR tool (`ManagePullRequest`) or invent another host" not in procedure
    assert "hands the files and the command to" not in repro and "kyber_pr_media.py" in repro
    assert "kyber_pr_media.py" in fix_bug
