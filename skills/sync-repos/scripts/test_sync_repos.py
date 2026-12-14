#!/usr/bin/env python3
"""Tests for sync_repos.py against throwaway repos with local bare remotes.

Run: python test_sync_repos.py   (needs git on PATH; no network, no real gh)
"""

from __future__ import annotations

import contextlib
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # pragma: allowlist secret
sys.path.insert(0, str(Path(__file__).parent))
import sync_repos  # noqa: E402

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args], cwd=cwd, env={**os.environ, **GIT_ENV}, capture_output=True, text=True, check=True  # pragma: allowlist secret
    )
    return proc.stdout.strip()


def commit(repo: Path, name: str, text: str = "x") -> None:
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-qm", f"add {name}")


class SyncReposTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.root = self.base / "repos"
        self.root.mkdir()
        self.remotes = self.base / "remotes"
        self.remotes.mkdir()
        self.old_env = dict(os.environ)
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "SYNC_REPOS_ROOT"):
            os.environ.pop(key, None)

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self.old_env)
        self.tmp.cleanup()

    def make_repo(self, name: str, default: str = "main", where: Path | None = None) -> tuple[Path, Path]:
        """A clone of a fresh bare remote with one commit pushed on `default`."""
        bare = self.remotes / f"{name.replace('/', '_')}.git"
        git(self.base, "init", "-q", "--bare", "-b", default, str(bare))
        clone = (where or self.root) / name
        clone.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
        git(self.base, "clone", "-q", str(bare), str(clone))
        git(clone, "checkout", "-q", "-B", default)
        commit(clone, "a.txt")
        git(clone, "push", "-q", "-u", "origin", default)
        git(clone, "remote", "set-head", "origin", default)
        return clone, bare

    def push_from_elsewhere(self, bare: Path, filename: str, branch: str = "main") -> None:
        self.pushes = getattr(self, "pushes", 0) + 1
        other = self.base / f"other-{self.pushes}"
        git(self.base, "clone", "-q", "-b", branch, str(bare), str(other))
        commit(other, filename)
        git(other, "push", "-q", "origin", branch)

    def run_sync(self, *args: str) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = sync_repos.main(["--root", str(self.root), *args])
        return code, buf.getvalue()

    def row(self, out: str, name: str) -> str:
        for line in out.splitlines():
            if line.startswith(f"| {name} |"):
                return line
        self.fail(f"no row for {name} in:\n{out}")

    def fake_gh(self, script: str) -> None:
        bin_dir = self.base / "bin"
        bin_dir.mkdir(exist_ok=True)  # pragma: allowlist secret
        gh = bin_dir / "gh"
        gh.write_text("#!/bin/sh\n" + script + "\n")
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"

    def hide_gh(self) -> None:
        empty = self.base / "nogh"
        empty.mkdir(exist_ok=True)  # pragma: allowlist secret
        git_path = subprocess.run(["which", "git"], capture_output=True, text=True).stdout.strip()  # pragma: allowlist secret
        (empty / "git").symlink_to(git_path)
        os.environ["PATH"] = str(empty)

    def test_all_states(self) -> None:
        behind, behind_bare = self.make_repo("behind")
        self.push_from_elsewhere(behind_bare, "new1.txt")
        self.push_from_elsewhere(behind_bare, "new2.txt")
        self.make_repo("current")
        dirty, dirty_bare = self.make_repo("dirty")
        self.push_from_elsewhere(dirty_bare, "new.txt")
        (dirty / "a.txt").write_text("edited")
        ahead, _ = self.make_repo("ahead")
        commit(ahead, "local.txt")
        offbranch, off_bare = self.make_repo("offbranch")
        git(offbranch, "checkout", "-q", "-b", "feature")
        self.push_from_elsewhere(off_bare, "new.txt")
        diverged, div_bare = self.make_repo("diverged")
        commit(diverged, "local.txt")
        self.push_from_elsewhere(div_bare, "remote.txt")
        devrepo, dev_bare = self.make_repo("devrepo", default="dev")
        self.push_from_elsewhere(dev_bare, "new.txt", branch="dev")
        nested, nested_bare = self.make_repo("group/nested")
        self.push_from_elsewhere(nested_bare, "new.txt")

        self.fake_gh(
            'case "$PWD" in *devrepo) echo dev;; *) echo main;; esac'
        )
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)

        self.assertIn("| updated |", self.row(out, "behind"))
        self.assertIn("2 commit(s)", self.row(out, "behind"))
        self.assertTrue((behind / "new2.txt").exists())  # pragma: allowlist secret
        self.assertIn("already current", self.row(out, "current"))
        self.assertIn("uncommitted changes in 1 file", self.row(out, "dirty"))
        self.assertFalse((dirty / "new.txt").exists())  # pragma: allowlist secret
        self.assertEqual((dirty / "a.txt").read_text(), "edited")
        self.assertIn("1 local commit(s) not pushed", self.row(out, "ahead"))
        self.assertIn("on feature, default branch is main", self.row(out, "offbranch"))
        self.assertIn("diverged", self.row(out, "diverged"))
        self.assertEqual(git(diverged, "rev-list", "--count", "HEAD"), "2")
        self.assertIn("| updated |", self.row(out, "devrepo"))
        self.assertTrue((devrepo / "new.txt").exists())  # pragma: allowlist secret
        self.assertIn("| updated |", self.row(out, "group/nested"))
        self.assertIn("Default branch from: gh (", out)
        self.assertEqual(git(offbranch, "branch", "--show-current"), "feature")
        self.assertFalse((offbranch / "new.txt").exists())  # pragma: allowlist secret
        self.assertIn("origin/main", git(offbranch, "branch", "-r"))

    def test_gh_missing_falls_back_to_origin_head(self) -> None:
        repo, bare = self.make_repo("behind", default="dev")
        self.push_from_elsewhere(bare, "new.txt", branch="dev")
        self.hide_gh()
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertIn("| updated |", self.row(out, "behind"))
        self.assertTrue((repo / "new.txt").exists())  # pragma: allowlist secret
        self.assertIn("gh is not installed, used origin/HEAD", out)
        self.assertIn("Default branch from: origin/HEAD (1)", out)

    def test_gh_failing_falls_back_and_never_prints_token(self) -> None:
        repo, bare = self.make_repo("behind")
        self.push_from_elsewhere(bare, "new.txt")
        os.environ["GITHUB_TOKEN"] = "ghp_" + "A" * 36
        self.fake_gh(
            'echo "HTTP 401: Bad credentials ($GH_TOKEN)" >&2; test "$GH_TOKEN" = "$GITHUB_TOKEN" || echo "GH_TOKEN not set from GITHUB_TOKEN" >&2; exit 1'
        )
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertIn("| updated |", self.row(out, "behind"))
        self.assertIn("used origin/HEAD", out)
        self.assertNotIn("ghp_", out)

    def test_gh_gets_github_token_from_environment(self) -> None:
        self.make_repo("current")
        os.environ["GITHUB_TOKEN"] = "tok"
        self.fake_gh('test "$GH_TOKEN" = tok && echo main || exit 1')
        code, out = self.run_sync()
        self.assertIn("Default branch from: gh (1)", out)

    def test_fetch_failure_is_an_error_and_run_continues(self) -> None:
        broken, _ = self.make_repo("broken")
        ok, ok_bare = self.make_repo("ok")
        self.push_from_elsewhere(ok_bare, "new.txt")
        git(broken, "remote", "set-url", "origin", str(self.base / "does-not-exist.git"))
        self.hide_gh()
        code, out = self.run_sync()
        self.assertEqual(code, 2, out)
        self.assertIn("error", self.row(out, "broken"))
        self.assertIn("fetch failed", self.row(out, "broken"))
        self.assertIn("| updated |", self.row(out, "ok"))

    def test_dry_run_changes_nothing(self) -> None:
        repo, bare = self.make_repo("behind")
        self.push_from_elsewhere(bare, "new.txt")
        before = git(repo, "rev-parse", "HEAD")
        self.hide_gh()
        code, out = self.run_sync("--dry-run")
        self.assertIn("would update", self.row(out, "behind"))
        self.assertEqual(git(repo, "rev-parse", "HEAD"), before)

    def test_only_scopes_to_a_subset(self) -> None:
        a, a_bare = self.make_repo("a")
        b, b_bare = self.make_repo("b")
        self.push_from_elsewhere(a_bare, "new.txt")
        self.push_from_elsewhere(b_bare, "new.txt")
        self.hide_gh()
        code, out = self.run_sync("--only", "a")
        self.assertTrue((a / "new.txt").exists())  # pragma: allowlist secret
        self.assertFalse((b / "new.txt").exists())  # pragma: allowlist secret
        self.assertNotIn("| b |", out)

    def test_manifest_override_exclude_and_missing(self) -> None:
        a, a_bare = self.make_repo("a", default="trunk")
        self.push_from_elsewhere(a_bare, "new.txt", branch="trunk")
        git(a, "remote", "set-head", "origin", "-d")
        b, b_bare = self.make_repo("b")
        self.push_from_elsewhere(b_bare, "new.txt")
        (self.root / "repos.md").write_text(
            "# Repos\n\n| Repo | Description | Branch | Sync |\n| --- | --- | --- | --- |\n"
            "| a | the a repo | trunk | |\n| b | the b repo | | skip |\n| ghost | not cloned here | | |\n"
        )
        self.hide_gh()
        code, out = self.run_sync()
        self.assertIn("| updated |", self.row(out, "a"))
        self.assertIn("repos.md", out)
        self.assertIn("excluded in repos.md", self.row(out, "b"))
        self.assertFalse((b / "new.txt").exists())  # pragma: allowlist secret
        self.assertIn("not cloned): ghost", out)

    def test_notes_worktrees_submodules_and_dependency_files(self) -> None:
        repo, bare = self.make_repo("busy")
        git(repo, "worktree", "add", "-q", str(self.base / "wt"), "-b", "side")
        (repo / ".gitmodules").write_text("")
        git(repo, "add", ".gitmodules")
        git(repo, "commit", "-qm", "gitmodules")
        git(repo, "push", "-q")
        self.push_from_elsewhere(bare, "package-lock.json")
        self.hide_gh()
        code, out = self.run_sync()
        row = self.row(out, "busy")
        self.assertIn("| updated |", row)
        self.assertIn("extra worktree(s)", row)
        self.assertIn("has submodules", row)
        self.assertIn("dependency files changed: package-lock.json", row)

    def test_linked_worktree_under_root_is_ignored(self) -> None:
        repo, _ = self.make_repo("main-checkout")
        git(repo, "worktree", "add", "-q", str(self.root / "wt-copy"), "-b", "side")
        self.hide_gh()
        code, out = self.run_sync()
        self.assertIn("linked worktree", self.row(out, "wt-copy"))

    def test_missing_root_is_fatal(self) -> None:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = sync_repos.main(["--root", str(self.base / "nope")])
        self.assertEqual(code, 1)
        self.assertIn("Root folder not found", err.getvalue())

    def test_untracked_files_do_not_block(self) -> None:
        repo, bare = self.make_repo("scratch")
        (repo / "notes.tmp").write_text("scratch")
        self.push_from_elsewhere(bare, "new.txt")
        self.hide_gh()
        code, out = self.run_sync()
        self.assertIn("| updated |", self.row(out, "scratch"))
        self.assertEqual((repo / "notes.tmp").read_text(), "scratch")


if __name__ == "__main__":
    unittest.main()
