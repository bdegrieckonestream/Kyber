#!/usr/bin/env python3
"""Put screenshots and videos in a PR body or comment as media GitHub renders inline, never as a Cursor link.

Usage:
  kyber_pr_media.py mode --repo OWNER/NAME
  kyber_pr_media.py publish --repo OWNER/NAME --key KEY --out FILE [--branch B] [--remote URL] FILE[#alt] ...
  kyber_pr_media.py check --repo OWNER/NAME (--pr N | --comment ID) [--images N]
  kyber_pr_media.py clean-body --repo OWNER/NAME --pr N --out FILE [--apply]

mode        says how media can reach a PR from here. `attach`: gh is a user (the user's own login, or GH_TOKEN on a
            cloud VM) on gh 2.99.0 or later, so `gh pr comment --attach` / `gh pr edit --attach` upload real
            `user-attachments` that play videos inline. `branch`: gh is the Cursor GitHub App or a bot (a Teams run),
            which GitHub refuses attachment uploads, so use `publish`. Reads only.
publish     pushes the files to the repo's media branch (default `kyber-media`, an orphan branch that shares no
            history with the code, so the PR's diff never holds media) under `<KEY>/`, with plain git: the push a
            Teams run can already make. Nothing in the working folder changes. A video becomes an inline GIF (ffmpeg,
            shrunk until it is under --gif-max-mb) plus an H.264 MP4 linked under it. Writes Markdown to --out whose
            URLs are pinned to the media commit (GitHub `blob/<sha>/<path>` URLs with `raw` on), so a later
            push never changes what a PR shows. Paste that Markdown into the body or a comment with any PR tool: it
            holds no local path for a tool to rewrite into a link. On a private repo the images render for anyone
            who can read the repo, the same audience as the PR. Prints one JSON report.
check       reads the PR body (--pr) or a comment (--comment) and its rendered HTML, and fails on what reviewers
            can't open: a cursor.com link (artifact pages, agent links, the Cursor PR tool's footer), an
            /opt/cursor path, a `](./` local path, a `#file=` link, a media-branch URL not pinned to a commit, or
            fewer rendered `<img` than --images. Prints no rendered `src` (they can carry signed tokens).
clean-body  writes the PR body without the Cursor PR tool's markers and footer or any other cursor.com link to
            --out. With --apply, and gh allowed to write to the repo, it edits the PR and reads it back.

Exit 0: done (mode, publish, clean-body) or clean (check). 1: check found something, named in `findings`.
2: bad input, or git, ffmpeg or gh failed. 3: clean-body --apply with a gh that can't write here; the report
holds the command for someone who can.

Standard library only. Prints no secret: git and gh hold the tokens.
"""

from __future__ import annotations

import abc
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kyber_pr_meta as pm  # noqa: E402

BadInput, ForgeError = pm.BadInput, pm.ForgeError
EXIT_OK, EXIT_FOUND, EXIT_BAD, EXIT_READ_ONLY = 0, 1, 2, 3
BRANCH = "kyber-media"
ATTACH_GH = (2, 99, 0)
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
VIDEOS = {".webm", ".mp4", ".mov", ".mkv"}
GIF_STEPS = ((960, 10), (800, 8), (640, 6), (480, 5))
SLUG = re.compile(r"^[\w.-]+/[\w.-]+$")
SAFE_KEY = re.compile(r"[^\w.-]+")
BRANCH_README = (
    "# Media for pull requests\n\n"
    "Screenshots and videos that Kyber's `kyber_pr_media.py publish` embeds in PR descriptions and comments.\n"
    "Each PR links a file at a fixed commit, so this branch only grows. It shares no history with the code: never merge it.\n"
)
CURSOR_MARKERS = re.compile(r"[ \t]*<!-- CURSOR_AGENT_PR_BODY_(?:BEGIN|END) -->[ \t]*\n?")
CURSOR_HTML_LINK = re.compile(r"<a\b[^>]*href=\"https?://(?:[\w-]+\.)*cursor\.com[^\"]*\"[^>]*>.*?</a>(?:&nbsp;)?", re.S | re.I)
CURSOR_MD_LINK = re.compile(r"!?\[[^\]]*\]\(https?://(?:[\w-]+\.)*cursor\.com[^)]*\)", re.I)
CURSOR_URL = re.compile(r"https?://(?:[\w-]+\.)*cursor\.com\S*", re.I)
EMPTY_DIV = re.compile(r"<div>\s*</div>", re.I)
FINDINGS = (
    (re.compile(r"cursor\.com", re.I), "a cursor.com link (artifact page, agent link or the Cursor PR tool's footer): run clean-body, or republish the media"),
    (re.compile(r"/opt/cursor"), "an /opt/cursor path: publish the file and use its GitHub URL"),
    (re.compile(r"\]\(\./"), "a `](./` local path: publish the file and use its GitHub URL"),
    (re.compile(r"#file="), "a `#file=` link: publish the file and use its GitHub URL"),
)


@dataclass
class Media:
    source: str
    kind: str
    alt: str
    path: str
    url: str = ""
    link_path: str | None = None
    link_url: str | None = None
    bytes: int = 0


class MediaStore(abc.ABC):
    """Where published media lives; returns the commit every URL is pinned to."""

    @abc.abstractmethod
    def put(self, files: dict[str, Path], message: str) -> str: ...


class GitBranchStore(MediaStore):
    """An orphan branch on a git remote, written with plumbing in a throwaway repo so no checkout is touched."""

    def __init__(self, remote: str, branch: str = BRANCH, git: str = "git", attempts: int = 3):
        self._remote, self._branch, self._git, self._attempts = remote, branch, git, attempts

    def _run(self, repo: Path, *args: str, env: dict | None = None, check: bool = True) -> subprocess.CompletedProcess:  # pragma: allowlist secret
        done = subprocess.run([self._git, "-C", str(repo), *args], capture_output=True, text=True, env={**os.environ, **(env or {})}, timeout=300)  # pragma: allowlist secret
        if check and done.returncode:
            said = (done.stderr or done.stdout).strip().splitlines()
            raise ForgeError(f"git {args[0]} failed: {said[-1] if said else done.returncode}")
        return done

    def _tip(self, repo: Path) -> str | None:
        fetched = self._run(repo, "fetch", "--quiet", "--depth", "1", self._remote, f"+refs/heads/{self._branch}:refs/kyber/tip", check=False)  # pragma: allowlist secret
        if fetched.returncode:
            if "couldn't find remote ref" in fetched.stderr.lower():
                return None
            said = fetched.stderr.strip().splitlines()
            raise ForgeError(f"git fetch {self._branch} failed: {said[-1] if said else fetched.returncode}")
        return self._run(repo, "rev-parse", "refs/kyber/tip").stdout.strip()

    def put(self, files: dict[str, Path], message: str) -> str:
        with tempfile.TemporaryDirectory(prefix="kyber-media-") as tmp:
            repo = Path(tmp) / "repo.git"
            subprocess.run([self._git, "init", "--quiet", "--bare", str(repo)], check=True, capture_output=True)  # pragma: allowlist secret
            index = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            ident = {key: os.environ.get(key, value) for key, value in (
                ("GIT_AUTHOR_NAME", "Kyber"), ("GIT_AUTHOR_EMAIL", "kyber@users.noreply.github.com"),
                ("GIT_COMMITTER_NAME", "Kyber"), ("GIT_COMMITTER_EMAIL", "kyber@users.noreply.github.com"))}
            readme = Path(tmp) / "README.md"
            readme.write_text(BRANCH_README, encoding="utf-8")
            last = ""
            for _ in range(self._attempts):
                parent = self._tip(repo)
                self._run(repo, "read-tree", parent or "--empty", env=index)
                entries = dict(files) if parent else {"README.md": readme, **files}
                for path, source in entries.items():
                    blob = self._run(repo, "hash-object", "-w", str(source)).stdout.strip()
                    self._run(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=index)
                tree = self._run(repo, "write-tree", env=index).stdout.strip()
                if parent and tree == self._run(repo, "rev-parse", f"{parent}^{{tree}}").stdout.strip():
                    return parent
                commit = self._run(repo, "commit-tree", tree, *(["-p", parent] if parent else []), "-m", message, env=ident).stdout.strip()
                pushed = self._run(repo, "push", "--quiet", self._remote, f"{commit}:refs/heads/{self._branch}", check=False)  # pragma: allowlist secret
                if not pushed.returncode:
                    return commit
                last = (pushed.stderr.strip().splitlines() or [str(pushed.returncode)])[-1]
                if not re.search(r"non-fast-forward|fetch first|rejected|stale info|cannot lock ref", pushed.stderr, re.I):
                    break
            raise ForgeError(f"git push to {self._branch} failed: {last}")


class Encoder(abc.ABC):
    """Turns a video into what a PR can show: an inline GIF and a linkable MP4."""

    @abc.abstractmethod
    def gif(self, source: Path, target: Path, max_bytes: int) -> Path: ...

    @abc.abstractmethod
    def mp4(self, source: Path, target: Path) -> Path | None: ...


class FfmpegEncoder(Encoder):
    def __init__(self, ffmpeg: str | None = None):
        self._ffmpeg = ffmpeg or os.environ.get("KYBER_FFMPEG") or shutil.which("ffmpeg")

    def _run(self, *args: str) -> bool:
        if not self._ffmpeg:
            raise ForgeError("ffmpeg is not on PATH (or KYBER_FFMPEG); a video can't become an inline GIF without it")
        return subprocess.run([self._ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, timeout=600).returncode == 0  # pragma: allowlist secret

    def gif(self, source: Path, target: Path, max_bytes: int) -> Path:
        for width, fps in GIF_STEPS:
            graph = f"fps={fps},scale='min({width},iw)':-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5"
            if not self._run("-i", str(source), "-vf", graph, "-loop", "0", str(target)):
                raise ForgeError(f"ffmpeg could not make a GIF of {source.name}")
            if target.stat().st_size <= max_bytes:
                break
        return target

    def mp4(self, source: Path, target: Path) -> Path | None:
        if source.suffix.lower() == ".mp4":
            return source
        ok = self._run("-i", str(source), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28", "-preset", "veryfast",
                       "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", "-an", str(target))
        return target if ok else None


class MediaForge(abc.ABC):
    """What this script reads from and writes to the PR's host."""

    @abc.abstractmethod
    def identity(self) -> str: ...

    @abc.abstractmethod
    def gh_version(self) -> tuple[int, ...]: ...

    @abc.abstractmethod
    def permissions(self, slug: str) -> dict[str, bool]: ...

    @abc.abstractmethod
    def text(self, slug: str, pr: int | None, comment: int | None) -> tuple[str, str]: ...

    @abc.abstractmethod
    def edit_body(self, slug: str, pr: int, body_file: Path) -> None: ...


class GhMediaForge(MediaForge):
    def __init__(self, gh: str = "gh"):
        self._gh = gh
        self._meta = pm.GhForge(gh)

    def identity(self) -> str:
        return self._meta.identity()

    def gh_version(self) -> tuple[int, ...]:
        try:
            out = subprocess.run([self._gh, "--version"], capture_output=True, text=True, timeout=30).stdout  # pragma: allowlist secret
        except FileNotFoundError:
            raise ForgeError("gh is not installed") from None
        found = re.search(r"(\d+)\.(\d+)\.(\d+)", out)
        return tuple(int(part) for part in found.groups()) if found else (0, 0, 0)

    def permissions(self, slug: str) -> dict[str, bool]:
        return self._meta.permissions(slug)

    def text(self, slug: str, pr: int | None, comment: int | None) -> tuple[str, str]:
        path = f"repos/{slug}/pulls/{pr}" if pr else f"repos/{slug}/issues/comments/{comment}"
        data = json.loads(self._meta._api(path, "-H", "Accept: application/vnd.github.full+json"))
        return data.get("body") or "", data.get("body_html") or ""

    def edit_body(self, slug: str, pr: int, body_file: Path) -> None:
        done = subprocess.run([self._gh, "pr", "edit", str(pr), "--repo", slug, "--body-file", str(body_file)], capture_output=True, text=True, timeout=120)  # pragma: allowlist secret
        if done.returncode:
            said = (done.stderr or done.stdout).strip().splitlines()
            raise ForgeError(said[-1] if said else "gh pr edit failed")


def parse_slug(text: str) -> str:
    if not SLUG.match(text):
        raise BadInput(f"{text!r} is not OWNER/NAME")
    return text


def parse_item(text: str) -> tuple[Path, str]:
    path, _, alt = text.partition("#")
    source = Path(path)
    if not source.is_file():
        raise BadInput(f"{path} is not a file")
    if source.suffix.lower() not in IMAGES | VIDEOS:
        raise BadInput(f"{source.name}: only images ({', '.join(sorted(IMAGES))}) and videos ({', '.join(sorted(VIDEOS))})")
    return source, alt.strip() or re.sub(r"[-_]+", " ", source.stem).strip()


def safe_key(key: str) -> str:
    cleaned = SAFE_KEY.sub("-", key.strip()).strip("-.")
    if not cleaned:
        raise BadInput(f"--key {key!r} has nothing usable in a path")
    return cleaned


def media_url(slug: str, commit: str, path: str) -> str:
    return f"https://github.com/{slug}/blob/{commit}/{quote(path)}?raw=true"  # pragma: allowlist secret


def markdown(items: list[Media]) -> str:
    blocks = []
    for item in items:
        block = f"![{item.alt}]({item.url})"
        if item.link_url:
            block += f"\n\n[{item.alt}: full video (MP4)]({item.link_url})"
        blocks.append(block)
    return "\n\n".join(blocks) + "\n"


def mode(forge: MediaForge, slug: str) -> tuple[int, dict]:
    who = forge.identity()
    version = forge.gh_version()
    user = who.startswith("user ") and not re.match(r"user cursor", who, re.I) and not who.endswith("[bot]")
    if user and version >= ATTACH_GH:
        why = f"gh is {who} on {'.'.join(map(str, version))}: `--attach` uploads user-attachments, and videos play inline"
        return EXIT_OK, {"mode": "attach", "identity": who, "why": why}
    reason = f"gh is {who}, which GitHub refuses attachment uploads" if not user else f"gh {'.'.join(map(str, version))} has no `--attach` (needs 2.99.0)"
    return EXIT_OK, {"mode": "branch", "identity": who, "why": f"{reason}; publish to the {BRANCH} branch of {slug} and paste its Markdown"}


def publish(store: MediaStore, encoder: Encoder, slug: str, key: str, items: list[tuple[Path, str]], out: Path, gif_max_mb: float) -> tuple[int, dict]:
    folder = safe_key(key)
    planned: list[Media] = []
    files: dict[str, Path] = {}
    with tempfile.TemporaryDirectory(prefix="kyber-media-enc-") as tmp:
        for source, alt in items:
            stem = re.sub(r"[^\w.-]+", "-", source.stem)
            if source.suffix.lower() in IMAGES:
                item = Media(str(source), "image", alt, f"{folder}/{stem}{source.suffix.lower()}")
                files[item.path] = source
            else:
                gif = encoder.gif(source, Path(tmp) / f"{stem}.gif", int(gif_max_mb * 1024 * 1024))
                video = encoder.mp4(source, Path(tmp) / f"{stem}.mp4") or source
                item = Media(str(source), "video", alt, f"{folder}/{stem}.gif", link_path=f"{folder}/{stem}{video.suffix.lower()}")
                files[item.path], files[item.link_path] = gif, video
            planned.append(item)
        commit = store.put(files, f"{folder}: {len(files)} file(s) for PR media")
        for item in planned:
            item.url = media_url(slug, commit, item.path)
            item.bytes = files[item.path].stat().st_size
            if item.link_path:
                item.link_url = media_url(slug, commit, item.link_path)
    text = markdown(planned)
    out.write_text(text, encoding="utf-8")
    big = [item.path for item in planned if item.bytes > gif_max_mb * 1024 * 1024]
    report = {"commit": commit, "branch": BRANCH, "markdown": str(out), "media": [asdict(item) for item in planned]}
    if big:
        report["warnings"] = [f"{path} is still over {gif_max_mb} MB at the smallest GIF step; GitHub may not show it" for path in big]
    return EXIT_OK, report


def check(forge: MediaForge, slug: str, pr: int | None, comment: int | None, images: int) -> tuple[int, dict]:
    body, html = forge.text(slug, pr, comment)
    findings = [f"{why} ({len(pattern.findall(body))}x)" for pattern, why in FINDINGS if pattern.search(body)]
    branch_url = re.compile(rf"https://github\.com/{re.escape(slug)}/(?:blob|raw)/([^/\s)]+)/", re.I)
    unpinned = sorted({ref for ref in branch_url.findall(body) if not re.fullmatch(r"[0-9a-f]{40}", ref)})
    if unpinned:
        findings.append(f"media URLs on a moving ref, not a commit: {', '.join(unpinned)}")
    rendered = len(re.findall(r"<img\b", html, re.I))
    if rendered < images:
        findings.append(f"{rendered} rendered <img> where {images} were expected")
    report = {"target": f"{slug}#{pr}" if pr else f"{slug} comment {comment}", "images": rendered,
              "videos": len(re.findall(r"<video\b", html, re.I)), "findings": findings}
    return (EXIT_FOUND if findings else EXIT_OK), report


def strip_cursor(body: str) -> str:
    text = CURSOR_MARKERS.sub("", body)
    text = CURSOR_HTML_LINK.sub("", text)
    text = CURSOR_MD_LINK.sub("", text)
    text = CURSOR_URL.sub("", text)
    text = EMPTY_DIV.sub("", text)
    lines = [line.rstrip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


def clean_body(forge: MediaForge, slug: str, pr: int, out: Path, apply: bool) -> tuple[int, dict]:
    body, _ = forge.text(slug, pr, None)
    cleaned = strip_cursor(body)
    out.write_text(cleaned, encoding="utf-8")
    report = {"target": f"{slug}#{pr}", "changed": cleaned.strip() != body.strip(), "body": str(out)}
    if not apply or not report["changed"]:
        return EXIT_OK, report
    writable, why = pm.can_write(forge, slug)
    report["why"] = why
    if not writable:
        report["command"] = f"gh pr edit {pr} --repo {slug} --body-file {out}"
        return EXIT_READ_ONLY, report
    forge.edit_body(slug, pr, out)
    after, _ = forge.text(slug, pr, None)
    report["applied"] = not CURSOR_URL.search(after)
    return (EXIT_OK if report["applied"] else EXIT_FOUND), report


def main(argv: list[str] | None = None, forge: MediaForge | None = None, store: MediaStore | None = None, encoder: Encoder | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)  # pragma: allowlist secret
    p_mode = sub.add_parser("mode")
    p_mode.add_argument("--repo", required=True)  # pragma: allowlist secret
    p_pub = sub.add_parser("publish")
    p_pub.add_argument("--repo", required=True)  # pragma: allowlist secret
    p_pub.add_argument("--key", required=True, help="the folder on the media branch: the PR (pr-123) or ticket (AIENG-1)")  # pragma: allowlist secret
    p_pub.add_argument("--out", required=True, type=Path, help="Markdown file to write")  # pragma: allowlist secret
    p_pub.add_argument("--branch", default=BRANCH)
    p_pub.add_argument("--remote", help="git remote URL (default https://github.com/OWNER/NAME.git)")
    p_pub.add_argument("--gif-max-mb", type=float, default=5.0)
    p_pub.add_argument("files", nargs="+", help="FILE or FILE#alt text, like gh's --attach")
    p_check = sub.add_parser("check")
    p_check.add_argument("--repo", required=True)  # pragma: allowlist secret
    target = p_check.add_mutually_exclusive_group(required=True)  # pragma: allowlist secret
    target.add_argument("--pr", type=int)
    target.add_argument("--comment", type=int)
    p_check.add_argument("--images", type=int, default=0, help="rendered images expected at least")
    p_clean = sub.add_parser("clean-body")
    p_clean.add_argument("--repo", required=True)  # pragma: allowlist secret
    p_clean.add_argument("--pr", required=True, type=int)  # pragma: allowlist secret
    p_clean.add_argument("--out", required=True, type=Path)  # pragma: allowlist secret
    p_clean.add_argument("--apply", action="store_true")  # pragma: allowlist secret
    args = parser.parse_args(argv)
    try:
        slug = parse_slug(args.repo)
        if args.action == "publish":
            items = [parse_item(text) for text in args.files]
            chosen = store or GitBranchStore(args.remote or f"https://github.com/{slug}.git", args.branch)
            code, report = publish(chosen, encoder or FfmpegEncoder(), slug, args.key, items, args.out, args.gif_max_mb)
            report["branch"] = args.branch
        else:
            forge = forge or GhMediaForge()
            if args.action == "mode":
                code, report = mode(forge, slug)
            elif args.action == "check":
                code, report = check(forge, slug, args.pr, args.comment, args.images)
            else:
                code, report = clean_body(forge, slug, args.pr, args.out, args.apply)
    except (BadInput, ForgeError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return EXIT_BAD
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
