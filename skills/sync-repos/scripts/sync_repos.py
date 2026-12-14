#!/usr/bin/env python3
"""Bring every git repo under a root up to the latest default branch.

Safe by design: a repo is only changed when it is on its default branch, has no
uncommitted changes to tracked files, and the update is a pure fast-forward.
Every other repo is skipped and the reason is reported. Every repo is fetched.
Nothing is ever cloned, stashed, reset, rebased or pushed.

Usage:
  python sync_repos.py                    # root: SYNC_REPOS_ROOT, C:\\dev\\repos, or /agent/repos
  python sync_repos.py --root D:\\code
  python sync_repos.py --only synapse,xperiflow
  python sync_repos.py --dry-run          # show what would change, change nothing

Standard library only; runs on Windows, macOS and Linux (Python 3.9+).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

LOCAL_ROOT = Path(r"C:\dev\repos")
CLOUD_ROOT = Path("/agent/repos")
MAX_DEPTH = 3
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", "bin", "obj", "dist", "build"}
DEP_FILES = (
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "uv.lock",
    "Pipfile.lock",
    "environment.yml",
    "environment.yaml",
)
GIT_TIMEOUT = 180
GH_TIMEOUT = 30
SECRET_RE = re.compile(r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|://[^/@\s]+:[^/@\s]+@)")


def redact(text: str) -> str:
    return SECRET_RE.sub(lambda m: "://***@" if m.group(0).startswith("://") else "***", text)


@dataclass
class RepoResult:
    name: str
    branch: str = "-"
    status: str = ""
    note: str = ""
    source: str = ""
    extras: list[str] = field(default_factory=list)

    @property
    def needs_attention(self) -> bool:
        return self.status.startswith(("skipped", "error"))


class Runner:
    """Runs git and gh with prompts disabled and secrets scrubbed from output."""

    def __init__(self, use_gh: bool):
        self.gh_state = "enabled" if use_gh else "disabled"
        self.gh_ok = 0
        self.gh_failed = 0
        self.env = dict(os.environ)
        self.env["GIT_TERMINAL_PROMPT"] = "0"
        self.env["GH_PROMPT_DISABLED"] = "1"
        self.env["GH_NO_UPDATE_NOTIFIER"] = "1"
        if not self.env.get("GH_TOKEN") and self.env.get("GITHUB_TOKEN"):
            self.env["GH_TOKEN"] = self.env["GITHUB_TOKEN"]

    def run(self, args: list[str], cwd: Path, timeout: int = GIT_TIMEOUT) -> tuple[int, str, str]:
        try:
            proc = subprocess.run(
                args,
                cwd=str(cwd),
                env=self.env,
                capture_output=True,  # pragma: allowlist secret
                text=True,  # pragma: allowlist secret
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                stdin=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            return 127, "", f"{args[0]} not found"
        except subprocess.TimeoutExpired:
            return 124, "", f"{args[0]} timed out after {timeout}s"
        return proc.returncode, proc.stdout.strip(), redact(proc.stderr.strip())

    def git(self, repo: Path, *args: str) -> tuple[int, str, str]:
        return self.run(["git", *args], repo)

    def gh_default_branch(self, repo: Path) -> str | None:
        if self.gh_state in ("disabled", "missing"):
            return None
        code, out, _ = self.run(
            ["gh", "repo", "view", "--json", "defaultBranchRef", "-q", ".defaultBranchRef.name"],
            repo,
            timeout=GH_TIMEOUT,
        )
        if code == 127:
            self.gh_state = "missing"
            return None
        if code == 0 and out:
            self.gh_ok += 1
            return out.splitlines()[0].strip()
        self.gh_failed += 1
        return None


def read_manifest(root: Path) -> dict[str, dict[str, str]]:
    """Read the optional `repos.md` table: Repo | Description | Branch | Sync."""
    path = root / "repos.md"
    if not path.is_file():
        return {}
    entries: dict[str, dict[str, str]] = {}
    columns: list[str] | None = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if columns is None:
            if cells and cells[0].lower() == "repo":
                columns = [c.lower() for c in cells]
            continue
        row = dict(zip(columns, cells))
        name = row.get("repo", "").replace("\\", "/").strip("/")
        if name:
            entries[name] = row
    return entries


def find_repos(root: Path) -> list[Path]:
    found: list[Path] = []

    def walk(directory: Path, depth: int) -> None:
        try:
            children = sorted(os.scandir(directory), key=lambda e: e.name.lower())
        except OSError:
            return
        if any(c.name == ".git" for c in children):
            found.append(directory)
            return
        if depth >= MAX_DEPTH:
            return
        for child in children:
            if child.name.startswith(".") or child.name in SKIP_DIRS:
                continue
            try:
                if child.is_dir(follow_symlinks=False):  # pragma: allowlist secret
                    walk(Path(child.path), depth + 1)
            except OSError:
                continue

    walk(root, 0)
    return found


def manifest_row(manifest: dict[str, dict[str, str]], rel: str) -> dict[str, str]:
    if rel in manifest:
        return manifest[rel]
    base = rel.rsplit("/", 1)[-1]
    return manifest.get(base, {})


def default_branch(runner: Runner, repo: Path, override: str) -> tuple[str | None, str, str]:
    """Return (branch, source, error)."""
    if override:
        return override, "repos.md", ""
    branch = runner.gh_default_branch(repo)
    if branch:
        return branch, "gh", ""
    for attempt in range(2):
        code, out, _ = runner.git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        if code == 0 and out.startswith("origin/"):
            return out[len("origin/"):], "origin/HEAD", ""
        if attempt == 0:
            runner.git(repo, "remote", "set-head", "origin", "-a")
    return None, "", "cannot find the default branch (gh unavailable and no origin/HEAD)"


def short(text: str, limit: int = 200) -> str:
    first = text.strip().splitlines()[0] if text.strip() else "no details"
    return first if len(first) <= limit else first[: limit - 3] + "..."


def sync_repo(runner: Runner, repo: Path, rel: str, row: dict[str, str], dry_run: bool) -> RepoResult:
    result = RepoResult(name=rel)

    code, git_dir, _ = runner.git(repo, "rev-parse", "--git-dir")
    code2, common_dir, _ = runner.git(repo, "rev-parse", "--git-common-dir")
    if code == 0 and code2 == 0:
        if (repo / git_dir).resolve() != (repo / common_dir).resolve():
            result.status = "skipped"
            result.note = "linked worktree (v1 ignores worktrees; sync its main checkout)"
            return result

    code, out, _ = runner.git(repo, "worktree", "list", "--porcelain")
    trees = sum(1 for ln in out.splitlines() if ln.startswith("worktree ")) if code == 0 else 0
    if trees > 1:
        result.extras.append(f"has {trees - 1} extra worktree(s), ignored")
    if (repo / ".gitmodules").is_file():
        result.extras.append("has submodules, not updated")

    code, out, _ = runner.git(repo, "symbolic-ref", "--short", "-q", "HEAD")
    current = out if code == 0 and out else ""
    result.branch = current or "(detached)"

    code, _, err = runner.git(repo, "remote", "get-url", "origin")
    if code != 0:
        result.status = "error"
        result.note = "no 'origin' remote"
        return result

    code, _, err = runner.git(repo, "fetch", "origin", "--prune")
    if code != 0:
        result.status = "error"
        result.note = f"fetch failed: {short(err)}"
        return result

    branch, source, problem = default_branch(runner, repo, row.get("branch", ""))
    if not branch:
        result.status = "error"
        result.note = problem
        return result
    result.source = source

    code, _, _ = runner.git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}")
    if code != 0:
        result.status = "error"
        result.note = f"origin/{branch} does not exist after fetch"
        return result

    if not current:
        result.status = "skipped"
        result.note = f"detached HEAD, default branch is {branch}"
        return result
    if current != branch:
        result.status = "skipped"
        result.note = f"on {current}, default branch is {branch}"
        return result

    code, out, err = runner.git(repo, "status", "--porcelain", "--untracked-files=no")
    if code != 0:
        result.status = "error"
        result.note = f"status failed: {short(err)}"
        return result
    if out:
        result.status = "skipped"
        result.note = f"uncommitted changes in {len(out.splitlines())} file(s)"
        return result

    code, out, err = runner.git(repo, "rev-list", "--left-right", "--count", f"HEAD...origin/{branch}")
    if code != 0:
        result.status = "error"
        result.note = f"compare failed: {short(err)}"
        return result
    ahead, behind = (int(n) for n in out.split())

    if ahead and behind:
        result.status = "skipped"
        result.note = f"diverged: {ahead} local commit(s) not pushed, {behind} new on origin"
        return result
    if ahead:
        result.status = "skipped"
        result.note = f"{ahead} local commit(s) not pushed"
        return result
    if not behind:
        result.status = "already current"
        return result

    _, old, _ = runner.git(repo, "rev-parse", "--short", "HEAD")
    _, new, _ = runner.git(repo, "rev-parse", "--short", f"origin/{branch}")
    span = f"{old}..{new}, {behind} commit(s)"
    if dry_run:
        result.status = "would update"
        result.note = span
        return result

    code, _, err = runner.git(repo, "merge", "--ff-only", f"origin/{branch}")
    if code != 0:
        result.status = "error"
        result.note = f"fast-forward failed: {short(err)}"
        return result
    result.status = "updated"
    result.note = span
    code, names, _ = runner.git(repo, "diff", "--name-only", old, "HEAD")
    if code == 0:
        changed = sorted(
            {n for n in names.splitlines() if n.rsplit("/", 1)[-1] in DEP_FILES or re.fullmatch(r"(.*/)?requirements[^/]*\.txt", n)}
        )
        if changed:
            result.extras.append("dependency files changed: " + ", ".join(changed[:5]))
    return result


def resolve_root(arg: str | None) -> tuple[Path | None, str]:
    if arg:
        return Path(arg).expanduser(), "custom root"
    env = os.environ.get("SYNC_REPOS_ROOT")
    if env:
        return Path(env).expanduser(), "custom root"
    if LOCAL_ROOT.is_dir():
        return LOCAL_ROOT, "local"
    if CLOUD_ROOT.is_dir():
        return CLOUD_ROOT, "cloud"
    return None, ""


def render(results: list[RepoResult], runner: Runner, root: Path, mode: str, dry_run: bool, listed_missing: list[str]) -> str:
    lines = [f"Root: {root} ({mode}){'  [dry run: nothing changed]' if dry_run else ''}", ""]
    lines.append("| Repo | Branch | Result | Note |")
    lines.append("| --- | --- | --- | --- |")
    for r in results:
        note = "; ".join(filter(None, [r.note, *r.extras])).replace("|", "/")
        lines.append(f"| {r.name} | {r.branch} | {r.status} | {note} |")
    counts: dict[str, int] = {}
    for r in results:
        key = r.status.split()[0] if r.status.startswith("skipped") or r.status.startswith("error") else r.status
        counts[key] = counts.get(key, 0) + 1
    lines += ["", "Summary: " + (", ".join(f"{n} {k}" for k, n in sorted(counts.items())) or "no repos found")]
    sources: dict[str, int] = {}
    for r in results:
        if r.source:
            sources[r.source] = sources.get(r.source, 0) + 1
    if sources:
        lines.append("Default branch from: " + ", ".join(f"{k} ({n})" for k, n in sorted(sources.items())))
    gh_notes = {
        "disabled": "gh not used (--no-gh)",
        "missing": "gh is not installed, used origin/HEAD",
    }
    if runner.gh_state in gh_notes:
        lines.append(gh_notes[runner.gh_state])
    elif runner.gh_failed and runner.gh_ok:
        lines.append("gh failed for some repos (not logged in or no access), used origin/HEAD for those")
    elif runner.gh_failed:
        lines.append("gh could not read the default branch (not logged in, no GH_TOKEN/GITHUB_TOKEN, or no access), used origin/HEAD")
    if listed_missing:
        lines.append("Listed in repos.md but not present here (not cloned): " + ", ".join(listed_missing))
    attention = [r for r in results if r.needs_attention]
    if attention:
        lines += ["", "Needs your attention:"]
        lines += [f"- {r.name}: {r.status}, {r.note}" for r in attention]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", help="Folder that holds the repos. Default: SYNC_REPOS_ROOT, C:\\dev\\repos, then /agent/repos.")
    parser.add_argument("--only", help="Comma-separated repo names or relative paths to sync; others are left alone.")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and report, but do not update anything.")  # pragma: allowlist secret
    parser.add_argument("--no-gh", action="store_true", help="Do not use gh; read the default branch from origin/HEAD.")  # pragma: allowlist secret
    parser.add_argument("--jobs", type=int, default=4, help="Repos to sync in parallel (default 4).")
    args = parser.parse_args(argv)

    root, mode = resolve_root(args.root)
    if root is None or not root.is_dir():
        shown = root or f"{LOCAL_ROOT} or {CLOUD_ROOT}"
        print(f"Root folder not found: {shown}. Pass --root or set SYNC_REPOS_ROOT.", file=sys.stderr)
        return 1

    runner = Runner(use_gh=not args.no_gh)
    manifest = read_manifest(root)
    repos = find_repos(root)
    only = {o.strip().replace("\\", "/").strip("/") for o in (args.only or "").split(",") if o.strip()}

    jobs: list[tuple[Path, str, dict[str, str]]] = []
    skipped: list[RepoResult] = []
    for repo in repos:
        rel = repo.relative_to(root).as_posix() if repo != root else repo.name
        row = manifest_row(manifest, rel)
        if only and rel not in only and repo.name not in only:
            continue
        if row.get("sync", "").lower() in ("skip", "no", "false", "exclude"):  # pragma: allowlist secret
            skipped.append(RepoResult(name=rel, status="skipped", note="excluded in repos.md"))
            continue
        jobs.append((repo, rel, row))

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(lambda j: sync_repo(runner, j[0], j[1], j[2], args.dry_run), jobs))
    results = sorted(results + skipped, key=lambda r: r.name.lower())

    present = {r.name for r in results} | {r.name.rsplit("/", 1)[-1] for r in results}
    present |= {p.relative_to(root).as_posix() for p in repos if p != root}
    listed_missing = sorted(n for n in manifest if n not in present)

    print(render(results, runner, root, mode, args.dry_run, listed_missing))
    if not results:
        return 1
    return 2 if any(r.status == "error" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
