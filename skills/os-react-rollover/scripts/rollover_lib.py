"""Shared helpers for the Stage 1 scripts: paths, the Lens store, git, subprocess timing.

Standard library only. Imported by prepare_page.py, build_solution_facts.py, and draft_requirements.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

LENS_HOME = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "sai" / "lens"
SHARED_HOME = LENS_HOME / "shared"
PRIVATE_HOME = LENS_HOME / "private"
LATEST = LENS_HOME / "latest.txt"
STORE_FILES = ("action_bindings", "adapters", "call_edges", "components", "dashboards", "derived_joins", "effects",
               "handlers", "members", "page_definitions", "parameters", "unknowns")
REPO_ROLES = ("solution", "frameworks", "xbr")
SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LENS_REPO = Path(r"C:\dev\repos\ai-solutions\ais-sdk-sensibleai")
# The Lens CLI is not part of this skill's repo: it is DataSenseSoftware/ais-sdk-sensibleai branch feature/sai-lens-v0.
LENS_REPO = Path(os.environ.get("SAI_LENS_REPO") or DEFAULT_LENS_REPO)
SAI_EXE = LENS_REPO / "eng" / "src" / "SensibleAI.Eng.Cli" / "bin" / "Debug" / "net10.0" / "sai.exe"
LENS_SOURCE_DIRS = (LENS_REPO / "eng" / "src" / "SensibleAI.Eng.Lens", LENS_REPO / "eng" / "src" / "SensibleAI.Eng.Cli")
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def lp(path: Path | str) -> str:
    """Absolute path with the Windows long-path prefix, for open() on deep project/ paths."""
    text = str(Path(path).resolve())
    if os.name == "nt" and not text.startswith("\\\\?\\"):
        return "\\\\?\\" + text
    return text


def read_text(path: Path | str) -> str:
    raw = Path(lp(path)).read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", errors="replace")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def loads_lenient(text: str) -> tuple[dict | None, int]:
    """`sai lens page --json` can emit a string value with unescaped quotes (Lens v0). The output is indented, one
    scalar per line, so re-escaping the inner quotes of such lines repairs it. Returns (record, lines repaired)."""
    if not text.strip():
        return None, 0
    try:
        return json.loads(text), 0
    except json.JSONDecodeError:
        pass
    fixed, repaired = [], 0
    line_re = re.compile(r'^(\s*(?:"[^"\\]+":\s*)?")(.*)("(?:,)?)\s*$')
    for line in text.splitlines():
        m = line_re.match(line)
        if m and re.search(r'(?<!\\)"', m.group(2)):
            inner = re.sub(r'(?<!\\)"', r'\\"', m.group(2))
            line = f"{m.group(1)}{inner}{m.group(3)}"
            repaired += 1
        fixed.append(line)
    try:
        return json.loads("\n".join(fixed)), repaired
    except json.JSONDecodeError:
        return None, repaired


def load_jsonl(store: Path, name: str) -> list[dict]:
    with open(store / f"{name}.jsonl", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class Timer:
    """Records the wall time of each named step; rendered into the run README and summary."""

    def __init__(self) -> None:
        self.start = time.perf_counter()
        self.rows: list[tuple[str, float, str]] = []

    def run(self, label: str, func, *args, note: str = "", **kwargs):
        began = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            self.rows.append((label, time.perf_counter() - began, note))

    def add(self, label: str, seconds: float, note: str = "") -> None:
        self.rows.append((label, seconds, note))

    def total(self) -> float:
        return time.perf_counter() - self.start


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 1800) -> tuple[int, bytes, bytes, float]:
    began = time.perf_counter()
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    return proc.returncode, proc.stdout, proc.stderr, time.perf_counter() - began


def git(repo: Path, *args: str) -> str:
    code, out, err, _ = run(["git", "-C", str(repo), *args], timeout=120)
    if code != 0:
        raise RuntimeError(f"git {' '.join(args)} in {repo}: {err.decode(errors='replace').strip()}")
    return out.decode("utf-8", errors="replace").strip()


def repo_state(repo: Path, fetch: bool = False) -> dict:
    """Commit, dirty flag, branch, and whether HEAD equals origin/dev (local ref unless fetch)."""
    state: dict = {"path": str(repo)}
    if fetch:
        try:
            git(repo, "fetch", "origin", "dev", "--quiet")
            state["fetched"] = True
        except RuntimeError as exc:
            state["fetched"] = f"failed: {exc}"
    state["commit"] = git(repo, "rev-parse", "HEAD")
    state["branch"] = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    porcelain = git(repo, "status", "--porcelain", "--untracked-files=no")
    state["dirty"] = bool(porcelain)
    state["dirty_files"] = porcelain.splitlines()[:10]
    try:
        state["origin_dev"] = git(repo, "rev-parse", "origin/dev")
    except RuntimeError:
        state["origin_dev"] = None
    state["at_origin_dev"] = state["origin_dev"] == state["commit"]
    return state


def store_key(states: dict, variant: str | None) -> str:
    xbr = states.get("xbr")
    key = f"{states['solution']['commit'][:12]}-{states['frameworks']['commit'][:8]}-{xbr['commit'][:8] if xbr else 'noxbr'}"
    return f"{key}-{variant}" if variant else key


def index_variant(projects: list[str], config: Path | None, os_app_path: str | None) -> str | None:
    """A non-default index (projects, config, OneStream assembly folder) gets its own store."""
    if not projects and config is None and not os_app_path:
        return None
    digest = hashlib.sha256()
    digest.update(json.dumps(sorted(projects)).encode())
    if config is not None:
        digest.update(config.read_bytes())
    digest.update((os_app_path or "").encode())
    return "v" + digest.hexdigest()[:8]


def manifest_matches(store: Path, states: dict) -> tuple[bool, str]:
    manifest_path = store / "manifest.json"
    if not manifest_path.exists():
        return False, "no manifest.json"
    missing = [name for name in STORE_FILES if not (store / f"{name}.jsonl").exists()]
    if missing:
        return False, f"missing {missing}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_name = {s["name"]: s for s in manifest.get("sources") or []}
    for role in REPO_ROLES:
        want = states.get(role)
        have = by_name.get(role)
        if want is None:
            if have is not None:
                return False, f"store indexed {role}, this run has none"
            continue
        if have is None or have.get("commit") != want["commit"]:
            return False, f"{role} commit {have and have.get('commit')} != {want['commit']}"
        if have.get("dirty"):
            return False, f"{role} was dirty when indexed"
    return True, "commits match, all clean"


def newest_source_mtime() -> float:
    newest = 0.0
    for root in LENS_SOURCE_DIRS:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("bin", "obj")]
            for name in filenames:
                if name.endswith((".cs", ".csproj", ".json", ".props", ".targets")):
                    newest = max(newest, os.path.getmtime(os.path.join(dirpath, name)))
    return newest


def ensure_sai(log: list[str]) -> Path:
    """Build sai.exe once if it is missing or older than the Lens and CLI sources. Never calls sai.ps1."""
    missing = [d for d in LENS_SOURCE_DIRS if not d.is_dir()]
    if missing:
        raise RuntimeError(
            "The Lens CLI is missing: " + ", ".join(str(d) for d in missing) + ". `sai lens index` needs "
            "DataSenseSoftware/ais-sdk-sensibleai branch feature/sai-lens-v0 (set SAI_LENS_REPO to its checkout). "
            "Stop and tell the user; do not fake the index. See SETUP.md, 'The Lens CLI'.")
    if SAI_EXE.exists() and SAI_EXE.stat().st_mtime >= newest_source_mtime():
        log.append(f"sai.exe current ({time.strftime('%Y-%m-%d %H:%M', time.localtime(SAI_EXE.stat().st_mtime))}); no build")
        return SAI_EXE
    code, out, err, secs = run(["dotnet", "build", str(LENS_REPO / "eng" / "src" / "SensibleAI.Eng.Cli"), "-nologo",
                                "-v", "q", "-clp:ErrorsOnly"], timeout=900)
    if code != 0 or not SAI_EXE.exists():
        raise RuntimeError(f"dotnet build failed ({code}): {(out + err).decode(errors='replace')[-2000:]}")
    log.append(f"sai.exe was older than the Lens sources; dotnet build {secs:.0f} s")
    return SAI_EXE


class LatestGuard:
    """Saves latest.txt's exact bytes and restores them; `sai lens index --out` rewrites it (Lens v0)."""

    def __enter__(self):
        self.saved = LATEST.read_bytes() if LATEST.exists() else None
        return self

    def __exit__(self, *exc) -> None:
        current = LATEST.read_bytes() if LATEST.exists() else None
        if current == self.saved:
            return
        if self.saved is None:
            LATEST.unlink(missing_ok=True)
        else:
            LATEST.write_bytes(self.saved)


def make_read_only(folder: Path) -> None:
    for item in folder.iterdir():
        if item.is_file():
            os.chmod(item, stat.S_IREAD)


def write_sidecar(final: Path, states: dict, extra: dict) -> None:
    sidecar = final.parent / f"{final.name}.json"
    body = {"store": str(final), "sources": {r: states[r]["commit"] for r in REPO_ROLES if states.get(r)},
            "written_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **extra}
    sidecar.write_text(json.dumps(body, indent=2), encoding="utf-8")


def adopt_store(source: Path, states: dict, key: str) -> Path:
    """Copy an existing, matching store into the shared scheme (verified by its manifest)."""
    ok, why = manifest_matches(source, states)
    if not ok:
        raise RuntimeError(f"cannot adopt {source}: {why}")
    final = SHARED_HOME / key
    if (final / "manifest.json").exists():
        return final
    temp = SHARED_HOME / f"{key}.adopting-{os.getpid()}"
    shutil.copytree(source, temp)
    os.replace(temp, final)
    make_read_only(final)
    write_sidecar(final, states, {"adopted_from": str(source)})
    return final


def index_store(sai: Path, states: dict, out: Path, projects: list[str], config: Path | None, os_app: str | None,
                run_dir: Path) -> float:
    cmd = [str(sai), "lens", "index", "--solution-repo", states["solution"]["path"],
           "--frameworks-repo", states["frameworks"]["path"], "--out", str(out)]
    if states.get("xbr"):
        cmd += ["--xbr-repo", states["xbr"]["path"]]
    for project in projects:
        cmd += ["--project", project]
    if config is not None:
        cmd += ["--config", str(config)]
    if os_app:
        cmd += ["--os-app-path", os_app]
    with LatestGuard():
        code, stdout, stderr, secs = run(cmd, timeout=3600)
    write_text(run_dir / "00-index.md", "```\n" + " ".join(cmd) + "\n```\n\n" + stdout.decode("utf-8", errors="replace"))
    write_text(run_dir / "00-index.stderr.txt", stderr.decode("utf-8", errors="replace"))
    if code != 0:
        raise RuntimeError(f"lens index failed ({code}); see {run_dir / '00-index.stderr.txt'}")
    return secs


def find_or_build_store(sai: Path, states: dict, variant: str | None, projects: list[str], config: Path | None,
                        os_app: str | None, run_dir: Path, slug: str, log: list[str]) -> tuple[Path, str]:
    """Shared read-only store per commit set; a dirty input forces a private store. Returns (store, how)."""
    key = store_key(states, variant)
    dirty = [r for r in REPO_ROLES if states.get(r) and states[r]["dirty"]]
    if dirty:
        store = PRIVATE_HOME / f"{slug}-{key}-dirty"
        if (store / "manifest.json").exists():
            log.append(f"dirty input ({', '.join(dirty)}): reusing this run's private store")
            return store, "private (reused)"
        store.parent.mkdir(parents=True, exist_ok=True)
        secs = index_store(sai, states, store, projects, config, os_app, run_dir)
        log.append(f"dirty input ({', '.join(dirty)}): indexed a private store in {secs:.0f} s")
        return store, f"private (indexed {secs:.0f} s)"

    final = SHARED_HOME / key
    ok, why = manifest_matches(final, states)
    if ok:
        log.append(f"shared store found: {why}")
        return final, "shared (reused)"
    if final.exists():
        raise RuntimeError(f"{final} exists but does not match this commit set ({why}); inspect it, never overwrite")

    SHARED_HOME.mkdir(parents=True, exist_ok=True)
    lock = SHARED_HOME / f"{key}.lock"
    deadline = time.time() + 1800
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"pid {os.getpid()} {time.strftime('%H:%M:%S')}".encode())
            os.close(fd)
            break
        except FileExistsError:
            if (final / "manifest.json").exists():
                log.append("another agent built the shared store while this run waited")
                return final, "shared (built by another agent)"
            if time.time() - lock.stat().st_mtime > 1800:
                lock.unlink(missing_ok=True)
                continue
            if time.time() > deadline:
                raise RuntimeError(f"timed out waiting for {lock}")
            time.sleep(10)
    try:
        temp = SHARED_HOME / f"{key}.building-{os.getpid()}"
        secs = index_store(sai, states, temp, projects, config, os_app, run_dir)
        ok, why = manifest_matches(temp, states)
        if not ok:
            raise RuntimeError(f"new store does not match the commit set: {why}")
        os.replace(temp, final)
        make_read_only(final)
        write_sidecar(final, states, {"indexed_seconds": round(secs, 1), "projects": projects,
                                      "config": str(config) if config else None})
        log.append(f"no shared store for this commit set; indexed once in {secs:.0f} s")
        return final, f"shared (indexed {secs:.0f} s)"
    finally:
        lock.unlink(missing_ok=True)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "page"


def short_member(member_id: str) -> str:
    """'M:Ns.Type.Method(args)' -> 'Type.Method'."""
    body = member_id.split(":", 1)[-1].split("(", 1)[0]
    parts = body.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else body


def short_type(type_name: str) -> str:
    return type_name.rsplit(".", 1)[-1]


def merge_ranges(lines: list[int], gap: int = 1) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for line in sorted(set(lines)):
        if out and line - out[-1][1] <= gap + 1:
            out[-1][1] = line
        else:
            out.append([line, line])
    return [(a, b) for a, b in out]


def fmt_ranges(ranges: list[tuple[int, int]], limit: int = 12) -> str:
    text = ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in ranges[:limit])
    return text + (f", ... ({len(ranges) - limit} more)" if len(ranges) > limit else "")
