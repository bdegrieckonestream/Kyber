#!/usr/bin/env python3
"""Report where a repo stands on Kyber's flow, so kyber-help can name the next step.

Usage: kyber_state.py [--repo DIR] [--docs DIR ...] [--done KEY,KEY ...] [--format text|json]

Read-only. It looks at:
- git: branch, default branch, uncommitted files, commits ahead of and behind
  origin/<default> (no fetch, so the counts are as of the last fetch);
- docs folders, newest first:
  - dated sessions, docs/worklog/<YYYY-MM-DD>-<topic>/ (also one or two
    folders down for monorepo packages): notes in brainstorming/, and specs
    (XXXX-spec-*.md, XXXX-design-*.md), implementation trackers
    (XXXX-impl-*.md) and ticket graphs (*tickets*.json) in designs/;
  - flat folders: docs/specs/ (the docs-layout slot's base fallback) and each
    --docs folder (one a docs-layout fill names): every other *.md is a spec,
    and *tickets*.json is a ticket graph;
  - any ledger.md;
- the newest ticket graph ({"tickets": [{"key", "blocked_by", optional
  "ready_for_agent" and "ready_reason"}]}): which tickets can start (the
  frontier), which are skipped (ready_for_agent "no", or missing when other
  tickets in the graph set it) and which are blocked. No tracker is read, so a
  blocker counts as done only when --done names it;
- unfinished Kyber runs for this repo in $KYBER_HOME/runs (default ~/.kyber/runs).

`stage` is the newest docs folder's place on the flow: idea, spec, tickets,
build, blocked or review. Exit 2 when --repo isn't a git work tree.

Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SESSION = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*")
WORKLOG_GLOBS = ("docs/worklog", "*/docs/worklog", "*/*/docs/worklog")
FLAT_DOCS = ("docs/specs",)
NOT_SPECS = {"readme.md", "index.md"}
SKIP_PARTS = {"node_modules", ".git", ".venv", "venv"}


class StateError(Exception):
    pass


def git(repo: Path, *args: str) -> str | None:
    result = subprocess.run(
        ["git", *args], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8"
    )
    return result.stdout.strip() if result.returncode == 0 else None


def git_state(repo: Path) -> dict:
    if git(repo, "rev-parse", "--is-inside-work-tree") != "true":
        raise StateError(f"{repo} is not a git work tree")
    branch = git(repo, "branch", "--show-current") or "(detached)"
    head = git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    default = head.split("/", 1)[1] if head else None
    if default is None:
        default = next((b for b in ("dev", "main", "master") if git(repo, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{b}")), None)
    status = git(repo, "status", "--porcelain") or ""
    ahead = behind = None
    if default:
        counts = git(repo, "rev-list", "--left-right", "--count", f"HEAD...origin/{default}")
        if counts:
            ahead, behind = (int(n) for n in counts.split())
    return {
        "branch": branch,
        "default": default,
        "uncommitted": len([line for line in status.splitlines() if line.strip()]),
        "ahead": ahead,
        "behind": behind,
    }


def files(folder: Path, pattern: str) -> list[Path]:
    return sorted(p for p in folder.glob(pattern) if p.is_file()) if folder.is_dir() else []


def names(paths: list[Path]) -> list[str]:
    return [p.name for p in paths]


def newest_date(paths: list[Path]) -> str:
    return max((dt.date.fromtimestamp(p.stat().st_mtime).isoformat() for p in paths), default="")


def by_mtime(paths: list[Path]) -> list[Path]:
    return sorted(paths, key=lambda p: (p.stat().st_mtime, p.name))


def folder_info(repo: Path, folder: Path, specs: list[Path], notes: list[Path], impl: list[Path],
                tickets: list[Path], date: str) -> dict:
    return {
        "path": folder.relative_to(repo).as_posix(),
        "date": date,
        "notes": names(notes),
        "specs": names(specs),
        "impl": names(impl),
        "tickets": names(by_mtime(tickets)),
        "graph": by_mtime(tickets)[-1].relative_to(repo).as_posix() if tickets else None,
        "ledgers": sorted(p.relative_to(folder).as_posix() for p in folder.rglob("ledger.md")),
    }


def session_info(repo: Path, folder: Path) -> dict:
    designs = folder / "designs"
    specs = sorted(set(files(designs, "[0-9][0-9][0-9][0-9]-spec-*.md") + files(designs, "[0-9][0-9][0-9][0-9]-design-*.md")))
    return folder_info(repo, folder, specs, files(folder / "brainstorming", "*.md"),
                       files(designs, "[0-9][0-9][0-9][0-9]-impl-*.md"), files(designs, "*tickets*.json"),
                       folder.name[:10])


def flat_info(repo: Path, folder: Path) -> dict:
    specs = [p for p in files(folder, "*.md") if p.name.lower() not in NOT_SPECS and p.name != "ledger.md"]
    tickets = files(folder, "*tickets*.json")
    return folder_info(repo, folder, specs, [], [], tickets, newest_date(specs + tickets))


def docs_folders(repo: Path, extra: list[Path]) -> list[dict]:
    found: list[dict] = []
    seen: set[Path] = set()
    for pattern in WORKLOG_GLOBS:
        for worklog in repo.glob(pattern):
            if SKIP_PARTS & set(worklog.relative_to(repo).parts) or not worklog.is_dir():
                continue
            for folder in sorted(worklog.iterdir()):
                if folder.is_dir() and SESSION.fullmatch(folder.name) and folder not in seen:
                    seen.add(folder)
                    found.append(session_info(repo, folder))
    for folder in [repo / f for f in FLAT_DOCS] + extra:
        folder = folder if folder.is_absolute() else repo / folder
        if folder.is_dir() and folder.resolve() not in {s.resolve() for s in seen}:
            seen.add(folder)
            found.append(flat_info(repo, folder))
    found = [f for f in found if f["notes"] or f["specs"] or f["impl"] or f["tickets"] or f["ledgers"]]
    return sorted(found, key=lambda f: (f["date"], f["path"]), reverse=True)


def frontier(graph: dict, done: set[str]) -> dict:
    """Split a ticket graph into frontier, skipped, blocked and done.

    A ticket is ready unless ready_for_agent says otherwise. When some tickets
    in the graph carry ready_for_agent, a ticket without it is not ready.
    """
    tickets = {t["key"]: t for t in graph.get("tickets", []) if isinstance(t, dict) and t.get("key")}
    tracks_ready = any("ready_for_agent" in t for t in tickets.values())
    cycle = find_cycle({k: [b for b in t.get("blocked_by") or [] if b in tickets] for k, t in tickets.items()})
    if cycle:
        return {"cycle": cycle, "frontier": [], "skipped": [], "blocked": [], "done": sorted(done & tickets.keys())}

    not_ready = {
        k for k, t in tickets.items()
        if tracks_ready and str(t.get("ready_for_agent", "")).lower() != "yes" and k not in done
    }
    result: dict = {"cycle": None, "frontier": [], "skipped": [], "blocked": [], "done": []}
    for key, ticket in tickets.items():
        if key in done:
            result["done"].append(key)
            continue
        if key in not_ready:
            reason = ticket.get("ready_reason") or ("no Ready for agent line" if not ticket.get("ready_for_agent") else "not ready")
            result["skipped"].append({"key": key, "summary": ticket.get("summary", ""), "reason": reason})
            continue
        waiting = [b for b in ticket.get("blocked_by") or [] if b not in done]
        if waiting:
            result["blocked"].append({"key": key, "summary": ticket.get("summary", ""), "by": waiting})
        else:
            result["frontier"].append({"key": key, "summary": ticket.get("summary", ""), "repo": ticket.get("repo") or ""})
    return result


def find_cycle(edges: dict[str, list[str]]) -> list[str] | None:
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        stack.append(node)
        for nxt in edges.get(node, []):
            if state.get(nxt) == 1:
                return stack[stack.index(nxt):] + [nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return None

    for node in sorted(edges):
        if node not in state:
            found = visit(node)
            if found:
                return found
    return None


def open_runs(repo_name: str) -> list[dict]:
    runs_dir = Path(os.environ.get("KYBER_HOME") or Path.home() / ".kyber") / "runs"
    runs = []
    for path in sorted(runs_dir.glob("*.json")) if runs_dir.is_dir() else []:
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(run, dict) and run.get("repo") == repo_name and not run.get("ended"):
            open_steps = [s for s in run.get("steps", []) if not s.get("ended")]
            runs.append({
                "id": run.get("id"),
                "playbook": run.get("playbook"),
                "task": run.get("task", ""),
                "started": run.get("started"),
                "open_step": open_steps[-1].get("title") if open_steps else None,
            })
    return runs


def stage(newest: dict | None, graph: dict | None) -> str:
    if newest is None:
        return "idea"
    if graph is not None:
        if graph["cycle"]:
            return "blocked"
        if graph["frontier"]:
            return "build"
        return "blocked" if graph["skipped"] or graph["blocked"] else "review"
    if newest["specs"]:
        return "tickets"
    return "spec" if newest["notes"] else "idea"


def collect(repo: Path, done: set[str], docs: list[Path] | None = None) -> dict:
    repo = repo.resolve()
    state: dict = {"repo": repo.name, "git": git_state(repo)}
    sessions = docs_folders(repo, docs or [])
    state["sessions"] = sessions[:3]
    newest = sessions[0] if sessions else None
    graph = None
    if newest and newest["graph"]:
        path = repo / newest["graph"]
        try:
            graph = frontier(json.loads(path.read_text(encoding="utf-8")), done)
            graph["file"] = path.relative_to(repo).as_posix()
        except (OSError, ValueError, AttributeError) as exc:
            state["tickets_error"] = f"{path.relative_to(repo).as_posix()}: {exc}"
    state["graph"] = graph
    state["stage"] = stage(newest, graph)
    state["open_runs"] = open_runs(repo.name)
    return state


def render(state: dict) -> str:
    g = state["git"]
    lines = [f"# kyber state: {state['repo']}"]
    sync = ""
    if g["ahead"] is not None:
        sync = f", {g['ahead']} ahead / {g['behind']} behind origin/{g['default']} (as of last fetch)"
    lines.append(f"branch: {g['branch']} (default: {g['default'] or 'unknown'}), {g['uncommitted']} uncommitted file(s){sync}")
    lines.append(f"stage: {state['stage']}")
    if not state["sessions"]:
        lines.append("docs: none")
    for s in state["sessions"]:
        lines.append(f"docs: {s['path']}")
        for label, key in (("notes", "notes"), ("specs", "specs"), ("impl", "impl"), ("tickets", "tickets"), ("ledgers", "ledgers")):
            if s[key]:
                lines.append(f"  {label}: {', '.join(s[key])}")
    if state.get("tickets_error"):
        lines.append(f"tickets: unreadable: {state['tickets_error']}")
    graph = state["graph"]
    if graph:
        lines.append(f"tickets: {graph['file']} (no tracker read; blockers count as done only via --done)")
        if graph["cycle"]:
            lines.append(f"  cycle: {' -> '.join(graph['cycle'])}")
        for t in graph["frontier"]:
            lines.append(f"  frontier: {t['key']} {t['summary']}" + (f" [{t['repo']}]" if t["repo"] else ""))
        for t in graph["skipped"]:
            lines.append(f"  skipped: {t['key']} {t['summary']} ({t['reason']})")
        for t in graph["blocked"]:
            lines.append(f"  blocked: {t['key']} {t['summary']} (by {', '.join(t['by'])})")
        if graph["done"]:
            lines.append(f"  done: {', '.join(graph['done'])}")
    if not state["open_runs"]:
        lines.append("open runs: none")
    for run in state["open_runs"]:
        step = f", at step: {run['open_step']}" if run["open_step"] else ""
        lines.append(f"open run: {run['id']} {run['playbook']} \"{run['task']}\" since {run['started']}{step}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="repo root (default: cwd)")
    parser.add_argument("--docs", action="append", type=Path, default=[], help="another docs folder to read, relative to --repo (repeatable)")
    parser.add_argument("--done", action="append", default=[], help="ticket keys known to be Done, comma-separated")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    done = {key.strip() for chunk in args.done for key in chunk.split(",") if key.strip()}
    try:
        state = collect(args.repo, done, args.docs)
    except StateError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(state, indent=2) if args.format == "json" else render(state), end="" if args.format == "text" else "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
