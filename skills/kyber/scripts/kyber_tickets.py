#!/usr/bin/env python3
"""Find the tickets in a prompt, group them by the environment they need, and render a batch's triage report.

Usage:
  kyber_tickets.py parse --task-file FILE|-
  kyber_tickets.py group --tickets FILE
  kyber_tickets.py report --results FILE [--expect REF,REF,...]

parse   prints one JSON list of the prompt's ticket references, in the order they first appear, each once:
        [{"ref": "AIENG-1", "url": "https://.../browse/AIENG-1"}, {"ref": "AIENG-2", "url": null}, ...].
        A reference is a tracker URL (a `/browse/<KEY>` or `selectedIssue=<KEY>` link, a GitHub issue URL, whose ref
        is `owner/repo#N`) or a bare key such as AIENG-12. A key inside another URL, a `NAME=value` and look-alikes
        such as UTF-8 or SHA-256 are not tickets.
group   reads a JSON list of {"ticket", "environment", "project"} (what reading each ticket found; environment and
        project may be null) and prints one JSON list with one entry per environment, in the order first seen:
        [{"environment": "aistage-ais1", "projects": ["13", "21"], "tickets": ["AIENG-1", "AIENG-2"]}, ...].
        Each entry is one surface brought up once for all of its tickets. Tickets with no environment or no project
        share an entry whose environment is null and whose projects are empty.
report  reads a JSON list of rows, one per ticket, each with ticket, project, repro, pr, screenshots, tests and
        skipped (strings; a duplicate's row has "duplicateOf": "<ticket>" and that ticket's PR), and prints the
        triage report as a Markdown table. With --expect, a ticket with no row fails, so no ticket drops out of the
        report. A missing or empty field fails and is named. Exits 2 on bad input.

Standard library only. Prints no secret: it reads only what it is given.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

KEY = r"[A-Z][A-Z0-9_]+-[1-9][0-9]*"
TRACKER_URL = re.compile(rf"https?://[^\s<>()\"']*?(?:/browse/|[?&]selectedIssue=)({KEY})(?![\w-])[^\s<>()\"']*")
GITHUB_ISSUE = re.compile(r"https?://github\.com/([\w.-]+)/([\w.-]+)/issues/(\d+)(?![\w-])[^\s<>()\"']*")
ANY_URL = re.compile(r"https?://[^\s<>()\"']+")
BARE_KEY = re.compile(rf"(?<![\w/.\-=#@$])({KEY})(?![\w-])")
NOT_TICKETS = {"UTF", "ISO", "SHA", "RFC", "TLS", "SSL", "HTTP", "GPT", "AES", "RSA", "PEP", "IPV", "MP", "ES"}
TRAILING = ".,;:)]"
COLUMNS = (("ticket", "Ticket"), ("project", "Project"), ("repro", "Repro"), ("pr", "PR"), ("screenshots", "Screenshots"), ("tests", "Tests"), ("skipped", "Skipped"))


class BadInput(ValueError):
    """Input the command can't use; the message says which."""


def parse_tickets(text: str) -> list[dict[str, str | None]]:
    found: list[tuple[int, str, str | None]] = []
    urls: list[tuple[int, int]] = []
    for match in TRACKER_URL.finditer(text):
        found.append((match.start(), match.group(1), match.group(0).rstrip(TRAILING)))
    for match in GITHUB_ISSUE.finditer(text):
        found.append((match.start(), f"{match.group(1)}/{match.group(2)}#{match.group(3)}", match.group(0).rstrip(TRAILING)))
    for match in ANY_URL.finditer(text):
        urls.append(match.span())
    for match in BARE_KEY.finditer(text):
        inside_url = any(start <= match.start() < end for start, end in urls)
        if not inside_url and match.group(1).split("-")[0] not in NOT_TICKETS:
            found.append((match.start(), match.group(1), None))
    tickets: dict[str, dict[str, str | None]] = {}
    for _, ref, url in sorted(found, key=lambda f: f[0]):
        entry = tickets.setdefault(ref, {"ref": ref, "url": None})
        entry["url"] = entry["url"] or url
    return list(tickets.values())


def group_tickets(tickets: list[dict]) -> list[dict]:
    groups: dict[str | None, dict] = {}
    for item in tickets:
        if not isinstance(item, dict) or not str(item.get("ticket") or "").strip():
            raise BadInput(f"each entry needs a ticket: {item!r}")
        env = str(item.get("environment") or "").strip() or None
        project = str(item.get("project") or "").strip() or None
        key = env if project else None
        group = groups.setdefault(key, {"environment": key, "projects": [], "tickets": []})
        if key and project not in group["projects"]:
            group["projects"].append(project)
        if item["ticket"] not in group["tickets"]:
            group["tickets"].append(item["ticket"])
    return list(groups.values())


def cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def render_report(rows: list[dict], expect: list[str]) -> str:
    problems: list[str] = []
    seen: dict[str, dict] = {}
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"row {index} is not an object")
            continue
        name = str(row.get("ticket") or f"row {index}")
        missing = [key for key, _ in COLUMNS if not str(row.get(key) or "").strip()]
        if missing:
            problems.append(f"{name}: no {', '.join(missing)}")
        seen[name] = row
    for name, row in seen.items():
        original = row.get("duplicateOf")
        if original and (original not in seen or seen[original].get("pr") != row.get("pr")):
            problems.append(f"{name}: duplicateOf {original} needs {original}'s row and the same PR")
    absent = [ref for ref in expect if ref not in seen]
    if absent:
        problems.append(f"no row for {', '.join(absent)}; every ticket in the batch gets one, reproduced or not")
    if problems:
        raise BadInput("; ".join(problems))
    lines = ["| " + " | ".join(title for _, title in COLUMNS) + " |", "|" + " --- |" * len(COLUMNS)]
    for row in rows:
        values = [cell(str(row[key])) for key, _ in COLUMNS]
        if row.get("duplicateOf"):
            values[0] += f" (duplicate of {cell(str(row['duplicateOf']))})"
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines) + "\n"


def read_json(path: str) -> list:
    try:
        data = json.loads(sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8"))
    except OSError as error:
        raise BadInput(f"can't read {path}: {error.strerror}") from None
    except ValueError as error:
        raise BadInput(f"{path} is not JSON: {error}") from None
    if not isinstance(data, list):
        raise BadInput(f"{path} must hold a JSON list")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)  # pragma: allowlist secret
    sub.add_parser("parse").add_argument("--task-file", required=True, help="the run's prompt, or - for stdin")  # pragma: allowlist secret
    sub.add_parser("group").add_argument("--tickets", required=True, help="JSON list of ticket, environment, project")  # pragma: allowlist secret
    rep = sub.add_parser("report")
    rep.add_argument("--results", required=True, help="JSON list of report rows")  # pragma: allowlist secret
    rep.add_argument("--expect", default="", help="comma-separated refs that must each have a row")
    args = parser.parse_args(argv)
    try:
        if args.action == "parse":
            try:
                text = sys.stdin.read() if args.task_file == "-" else Path(args.task_file).read_text(encoding="utf-8")
            except OSError as error:
                raise BadInput(f"can't read the prompt from {args.task_file}: {error.strerror}") from None
            print(json.dumps(parse_tickets(text)))
        elif args.action == "group":
            print(json.dumps(group_tickets(read_json(args.tickets))))
        else:
            expect = [r.strip() for r in args.expect.split(",") if r.strip()]
            sys.stdout.write(render_report(read_json(args.results), expect))
    except BadInput as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
