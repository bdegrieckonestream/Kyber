#!/usr/bin/env python3
"""Write a Kyber run's records: the run record, its usage line, and feedback entries.

Usage:
  kyber_run.py start --where local|cloud --repo NAME --playbook NAME --checkins LEVEL [--task TEXT]
  kyber_run.py use --run ID NAME [NAME ...]            skills by name, extensions as <owner>/<base>
  kyber_run.py step --run ID start N TITLE [--checkpoint TAG]
  kyber_run.py step --run ID end N [--status done|failed|skipped]
  kyber_run.py checkpoint --run ID TAG --outcome approved|changed|rejected|passed [--note TEXT]
  kyber_run.py finish --run ID --outcome pr|done|stopped|abandoned [--pr URL]
  kyber_run.py show --run ID [--format md|json]
  kyber_run.py feedback --author HANDLE --category C --severity S --title TEXT --happened TEXT ...
  kyber_run.py update FILE --note TEXT

The run record is $KYBER_HOME/runs/<id>.json (default ~/.kyber/runs), with a
Markdown copy written at `finish` for attaching to the PR; it embeds the run's
feedback entries so the retro can collect them from the PR. `finish` appends
one line to usage/YYYY-MM.md. `feedback` writes feedback/YYYY-MM-DD-<slug>.md
and refuses an entry CI would reject. `update` folds a repeat into an existing
entry as a dated paragraph.

Records go to the first of: --records DIR (the router passes the run block's
`records` line), $KYBER_RECORDS, else $KYBER_HOME/records. They never go into
the plugin folder unless you point --records or the `records` config key at it.
Nothing is committed or pushed.

Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kyber_config as kc  # noqa: E402
import kyber_records as kr  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
STEP_STATUSES = ("done", "failed", "skipped")
PASSED = "passed"
RUN_MARKER = "Kyber run record. The retro collects its usage line and feedback entries from this PR."
ENTRY_FENCE = "````"


class RunError(Exception):
    pass


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def stamp(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(text: str) -> dt.datetime:
    return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def minutes(start: str, end: str) -> float:
    return (parse_stamp(end) - parse_stamp(start)).total_seconds() / 60


def kyber_home() -> Path:
    return Path(os.environ.get("KYBER_HOME") or Path.home() / ".kyber")


def records_root(arg: Path | None) -> Path:
    if arg:
        return arg
    if os.environ.get("KYBER_RECORDS"):
        return Path(os.environ["KYBER_RECORDS"])
    return kyber_home() / "records"


def plugin_version(plugin: Path) -> str:
    try:
        return json.loads((plugin / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "0.0.0"


def run_path(run_id: str) -> Path:
    if not kr.RUN_ID.fullmatch(run_id):
        raise RunError(f"{run_id!r} is not a run id")
    return kyber_home() / "runs" / f"{run_id}.json"


def load_run(run_id: str) -> dict:
    path = run_path(run_id)
    if not path.is_file():
        raise RunError(f"no run record at {path}; start one with `kyber_run.py start`")
    return json.loads(path.read_text(encoding="utf-8"))


def save_run(run: dict) -> Path:
    path = run_path(run["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    return path


def require(value: str, pattern: str, what: str) -> str:
    if not re.fullmatch(pattern, value):
        raise RunError(f"{what} {value!r} must match {pattern}")
    return value


def start(args: argparse.Namespace) -> str:
    moment = now()
    run = {
        "id": f"{moment:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}",
        "kyber": plugin_version(args.plugin),
        "where": args.where,
        "repo": require(args.repo, r"[A-Za-z0-9._-]+", "repo"),
        "playbook": require(args.playbook, kr.NAME, "playbook"),
        "checkins": args.checkins,
        "task": args.task or "",
        "started": stamp(moment),
        "ended": None,
        "outcome": None,
        "pr": None,
        "skills": [],
        "extensions": [],
        "steps": [],
        "checkpoints": [],
        "feedback": [],
    }
    save_run(run)
    return run["id"]


def use(args: argparse.Namespace) -> None:
    run = load_run(args.run)
    for name in args.names:
        if "/" in name:
            require(name, rf"{kr.NAME}/{kr.NAME}", "extension")
            if name not in run["extensions"]:
                run["extensions"].append(name)
            name = name.split("/", 1)[1]
        require(name, kr.NAME, "skill")
        if name not in run["skills"]:
            run["skills"].append(name)
    save_run(run)


def find_step(run: dict, number: int) -> dict | None:
    return next((s for s in run["steps"] if s["n"] == number), None)


def step(args: argparse.Namespace) -> None:
    run = load_run(args.run)
    existing = find_step(run, args.n)
    if args.action == "start":
        if existing:
            existing["attempts"] += 1
            existing["ended"] = None
            existing["status"] = None
        elif not args.title:
            raise RunError(f"step {args.n} is new, so step start needs its title")
        else:
            run["steps"].append(
                {
                    "n": args.n,
                    "title": args.title,
                    "checkpoint": args.checkpoint,
                    "started": stamp(now()),
                    "ended": None,
                    "status": None,
                    "attempts": 1,
                }
            )
    else:
        if not existing:
            raise RunError(f"step {args.n} was never started")
        existing["ended"] = stamp(now())
        existing["status"] = args.status
    save_run(run)


def checkpoint(args: argparse.Namespace) -> None:
    run = load_run(args.run)
    run["checkpoints"].append(
        {"tag": args.tag, "stopped": args.outcome != PASSED, "outcome": args.outcome, "at": stamp(now()), "note": args.note or ""}
    )
    save_run(run)


def usage_cells(run: dict) -> list[str]:
    stopped: dict[str, str] = {}
    for cp in run["checkpoints"]:
        if cp["stopped"]:
            stopped.pop(cp["tag"], None)
            stopped[cp["tag"]] = cp["outcome"]
    started = parse_stamp(run["started"])
    return [
        started.strftime("%Y-%m-%dT%H:%MZ"),
        run["id"],
        run["where"],
        run["repo"],
        run["playbook"],
        run["checkins"],
        ", ".join(run["skills"]) or "-",
        ", ".join(run["extensions"]) or "-",
        ", ".join(f"{tag}={outcome}" for tag, outcome in stopped.items()) or "-",
        str(len(run["steps"])),
        str(round(minutes(run["started"], run["ended"]))),
        run["outcome"],
        run["kyber"],
    ]


def append_usage_row(root: Path, cells: list[str]) -> Path:
    """Append one usage row to its month's file, unless the run already has a row there."""
    errors = kr.validate_usage_row(cells)
    if errors:
        raise RunError("usage line rejected: " + "; ".join(errors))
    started = kr.STARTED.fullmatch(cells[0])
    path = root / "usage" / f"{started.group(1)}-{started.group(2)}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if cells[1] in text:
        return path
    if not text:
        text = f"{kr.usage_title(int(started.group(1)), int(started.group(2)))}\n\n{kr.usage_header()}\n"
    elif not text.endswith("\n"):
        text += "\n"
    path.write_text(text + kr.usage_row(cells) + "\n", encoding="utf-8")
    return path


def append_usage(root: Path, run: dict) -> Path:
    return append_usage_row(root, usage_cells(run))


def render_run(run: dict, records: Path | None = None) -> str:
    """The run record as Markdown for the PR. With `records`, each feedback entry's text is embedded
    so the retro can collect it from the PR when the run's own files are gone (a cloud run)."""

    def cell(text: object) -> str:
        return str(text).replace("|", "\\|").replace("\n", " ") if text not in (None, "") else "-"

    lines = [
        f"# Run {run['id']}",
        "",
        RUN_MARKER,
        "",
        "| Field | Value |",
        "| --- | --- |",
    ]
    for label, key in (
        ("Task", "task"),
        ("Repo", "repo"),
        ("Where", "where"),
        ("Playbook", "playbook"),
        ("Check-ins", "checkins"),
        ("Started (UTC)", "started"),
        ("Ended (UTC)", "ended"),
        ("Outcome", "outcome"),
        ("PR", "pr"),
        ("Kyber", "kyber"),
    ):
        lines.append(f"| {label} | {cell(run.get(key))} |")
    if run.get("ended"):
        lines.append(f"| Minutes | {minutes(run['started'], run['ended']):.1f} |")
    lines.append(f"| Skills | {cell(', '.join(run['skills']))} |")
    lines.append(f"| Extensions | {cell(', '.join(run['extensions']))} |")
    lines += ["", "## Steps", "", "| # | Step | Checkpoint | Started (UTC) | Minutes | Attempts | Status |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for s in run["steps"]:
        took = f"{minutes(s['started'], s['ended']):.1f}" if s["ended"] else "-"
        lines.append(
            f"| {s['n']} | {cell(s['title'])} | {cell(s['checkpoint'])} | {s['started']} | {took} | {s['attempts']} | {cell(s['status'])} |"
        )
    lines += ["", "## Checkpoints", "", "| Checkpoint | Stopped | Outcome | At (UTC) | Note |", "| --- | --- | --- | --- | --- |"]
    for cp in run["checkpoints"]:
        lines.append(f"| {cp['tag']} | {'yes' if cp['stopped'] else 'no'} | {cp['outcome']} | {cp['at']} | {cell(cp['note'])} |")
    if run.get("ended"):
        lines += ["", "## Usage line", "", kr.usage_row(usage_cells(run))]
    if run["feedback"]:
        lines += ["", "## Feedback entries", ""] + [f"- `{f}`" for f in run["feedback"]]
        for rel in run["feedback"]:
            path = records / rel if records else None
            if path is None or not path.is_file():
                continue
            lines += ["", f"<details><summary>{rel}</summary>", "", ENTRY_FENCE + "markdown"]
            lines += [path.read_text(encoding="utf-8").rstrip("\n"), ENTRY_FENCE, "", "</details>"]
    return "\n".join(lines) + "\n"


def finish(args: argparse.Namespace) -> str:
    run = load_run(args.run)
    if run["ended"]:
        raise RunError(f"run {run['id']} already finished at {run['ended']}")
    moment = stamp(now())
    for s in run["steps"]:
        if not s["ended"]:
            s["ended"], s["status"] = moment, "unfinished"
    run["ended"], run["outcome"], run["pr"] = moment, args.outcome, args.pr
    root = records_root(args.records)
    usage = append_usage(root, run)
    path = save_run(run)
    markdown = render_run(run, root)
    path.with_suffix(".md").write_text(markdown, encoding="utf-8")
    return f"{markdown}\nRun record: {path.with_suffix('.md')}\nUsage line appended to: {usage}\n"


def item_versions(plugin: Path, run: dict) -> dict[str, int]:
    def version(path: Path) -> int | None:
        if not path.is_file():
            return None
        match = re.search(r'^\s*kyber-version:\s*"?(\d+)"?\s*$', path.read_text(encoding="utf-8"), re.M)
        return int(match.group(1)) if match else None

    found: dict[str, int] = {}
    for name in ["kyber", *run["skills"]]:
        v = version(plugin / "skills" / name / "SKILL.md")
        if v:
            found[f"skill/{name}"] = v
    for entry in sorted((plugin / "skills").glob(f"*/playbooks/{run['playbook']}/PLAYBOOK.md")):
        v = version(entry)
        if v:
            found[f"playbook/{run['playbook']}"] = v
    if run["extensions"]:
        try:
            resolved = kc.resolve(plugin, kyber_home(), None)["extensions"]
        except (kc.ConfigError, OSError):
            resolved = {}
        for ext in run["extensions"]:
            layer, base = ext.split("/", 1)
            hit = resolved.get(base)
            v = version(Path(hit["path"])) if hit and hit["layer"] == layer else None
            if v:
                found[f"extension/{ext}"] = v
    return found


def feedback(args: argparse.Namespace) -> Path:
    today = now().date()
    fm: dict = {
        "title": args.title,
        "date": today,
        "author": args.author,
        "status": "open",
        "category": args.category,
        "severity": args.severity,
        "task-type": args.task_type,
        "repo": args.repo,
        "playbook": args.playbook,
        "step": args.step,
        "caught-at": args.caught_at,
        "earliest-catch": args.earliest_catch,
        "principle": args.principle,
        "cost": args.cost,
        "cause": args.cause,
        "fix-target": args.fix_target,
        "savings": args.savings,
        "related": args.related or [],
    }
    run = None
    if args.run:
        run = load_run(args.run)
        fm["run"] = run["id"]
        fm["repo"] = fm["repo"] or run["repo"]
        fm["playbook"] = fm["playbook"] or run["playbook"]
        fm["items"] = item_versions(args.plugin, run)
    fm = {k: v for k, v in fm.items() if v not in (None, "", [], {})}
    body = {
        kr.HAPPENED: args.happened,
        kr.WANTED: args.wanted or "",
        kr.CAUSE: args.cause_text or "",
        kr.FIX: args.fix or "",
    }
    folder = records_root(args.records) / "feedback"
    base = f"{today.isoformat()}-{kr.slugify(args.title)}"
    name, n = f"{base}.md", 2
    while (folder / name).exists():
        name, n = f"{base}-{n}.md", n + 1
    siblings = {p.name for p in folder.glob("*.md")} if folder.is_dir() else set()
    text = kr.render_feedback(fm, body)
    errors = kr.validate_feedback(name, fm, text.split("\n---\n", 1)[1], siblings, kr.load_principles(args.plugin))
    if errors:
        raise RunError("feedback entry rejected:\n" + "\n".join(f"  - {e}" for e in errors))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    if run is not None:
        run["feedback"].append(f"feedback/{name}")
        save_run(run)
    return path


def update(args: argparse.Namespace) -> Path:
    path = args.file
    if not path.is_file():
        raise RunError(f"{path} does not exist")
    text = path.read_text(encoding="utf-8")
    note = f"**Update, {now().date().isoformat()}.** {args.note.strip()}"
    if args.run:
        note += f" (run `{args.run}`)"
    marker = f"## {kr.HAPPENED}\n"
    at = text.find(marker)
    if at < 0:
        raise RunError(f"{path} has no '## {kr.HAPPENED}' section")
    nxt = text.find("\n## ", at + len(marker))
    if nxt < 0:
        text = text.rstrip("\n") + f"\n\n{note}\n"
    else:
        text = text[:nxt].rstrip("\n") + f"\n\n{note}\n" + text[nxt:]
    path.write_text(text, encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plugin", type=Path, default=PLUGIN_ROOT, help="plugin root (default: this script's plugin)")
    parser.add_argument("--records", type=Path, help="folder holding feedback/ and usage/")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("start")
    p.add_argument("--where", choices=kr.WHERE, required=True)
    p.add_argument("--repo", required=True)
    p.add_argument("--playbook", required=True)
    p.add_argument("--checkins", choices=kr.CHECKINS, required=True)
    p.add_argument("--task")

    p = sub.add_parser("use")
    p.add_argument("--run", required=True)
    p.add_argument("names", nargs="+")

    p = sub.add_parser("step")
    p.add_argument("--run", required=True)
    p.add_argument("action", choices=("start", "end"))
    p.add_argument("n", type=int)
    p.add_argument("title", nargs="?")
    p.add_argument("--checkpoint", choices=kr.CHECKPOINT_TAGS)
    p.add_argument("--status", choices=STEP_STATUSES, default="done")

    p = sub.add_parser("checkpoint")
    p.add_argument("--run", required=True)
    p.add_argument("tag", choices=kr.CHECKPOINT_TAGS)
    p.add_argument("--outcome", choices=(*kr.CHECKPOINT_OUTCOMES, PASSED), required=True)
    p.add_argument("--note")

    p = sub.add_parser("finish")
    p.add_argument("--run", required=True)
    p.add_argument("--outcome", choices=kr.OUTCOMES, required=True)
    p.add_argument("--pr")

    p = sub.add_parser("show")
    p.add_argument("--run", required=True)
    p.add_argument("--format", choices=("md", "json"), default="md")

    p = sub.add_parser("feedback")
    p.add_argument("--author", required=True)
    p.add_argument("--category", choices=kr.CATEGORIES, required=True)
    p.add_argument("--severity", choices=kr.SEVERITIES, required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--happened", required=True)
    p.add_argument("--wanted")
    p.add_argument("--run")
    p.add_argument("--task-type")
    p.add_argument("--repo")
    p.add_argument("--playbook")
    p.add_argument("--step")
    p.add_argument("--caught-at", choices=kr.CATCH_STAGES)
    p.add_argument("--earliest-catch", choices=kr.CATCH_STAGES)
    p.add_argument("--principle")
    p.add_argument("--cost")
    p.add_argument("--cause", choices=kr.CAUSES)
    p.add_argument("--cause-text")
    p.add_argument("--fix-target")
    p.add_argument("--savings")
    p.add_argument("--fix")
    p.add_argument("--related", action="append")

    p = sub.add_parser("update")
    p.add_argument("file", type=Path)
    p.add_argument("--note", required=True)
    p.add_argument("--run")

    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            print(start(args))
        elif args.command == "use":
            use(args)
        elif args.command == "step":
            step(args)
        elif args.command == "checkpoint":
            checkpoint(args)
        elif args.command == "finish":
            print(finish(args), end="")
        elif args.command == "show":
            run = load_run(args.run)
            markdown = render_run(run, records_root(args.records))
            print(json.dumps(run, indent=2) if args.format == "json" else markdown, end="" if args.format == "md" else "\n")
        elif args.command == "feedback":
            print(feedback(args))
        else:
            print(update(args))
    except RunError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
