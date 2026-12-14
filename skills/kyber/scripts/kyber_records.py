"""Kyber's record formats: feedback entries and usage lines, with their validation.

Shared by kyber_run.py (which writes records during a run) and
scripts/check_records.py (which checks them in CI), so a record the writer
accepts is a record CI accepts. Standard library only.

A feedback entry is feedback/YYYY-MM-DD-<slug>.md: YAML frontmatter, then
Markdown sections. A usage file is usage/YYYY-MM.md: a title, a fixed table
header, then one row per run, appended and never rewritten. PRINCIPLES.md
names the principles a principle-drift entry may cite.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

CATEGORIES = ("requirement-miss", "defect", "slow", "friction", "bottleneck", "clarity", "principle-drift")
SHIFT_LEFT = ("requirement-miss", "defect")
COST_SHAPED = ("slow", "bottleneck")
CATCH_STAGES = ("in-run", "self-review", "pr-review", "qa", "production")
SEVERITIES = ("low", "medium", "high")
STATUSES = ("open", "addressed", "dismissed")
CAUSES = ("measured", "suspected")
AGENT = "agent"

FEEDBACK_KEYS = (
    "title",
    "date",
    "author",
    "status",
    "category",
    "severity",
    "run",
    "task-type",
    "repo",
    "playbook",
    "step",
    "items",
    "caught-at",
    "earliest-catch",
    "principle",
    "cost",
    "cause",
    "fix-target",
    "savings",
    "related",
    "source",
    "resolution",
)
REQUIRED = ("title", "date", "author", "status", "category", "severity")
STRING_KEYS = ("title", "run", "task-type", "repo", "playbook", "step", "principle", "cost", "fix-target", "savings", "source", "resolution")

HAPPENED = "What happened"
WANTED = "What was wanted"
CAUSE = "Cause"
FIX = "Fix"

FEEDBACK_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)\.md")
HANDLE = re.compile(r"[a-z0-9][a-z0-9-]*")
ITEM_KEY = re.compile(r"(skill|playbook)/[a-z0-9][a-z0-9-]*|extension/[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*")
RUN_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")
HEADING = re.compile(r"^## (.+?)\s*$", re.M)

USAGE_NAME = re.compile(r"(\d{4})-(\d{2})\.md")
USAGE_COLUMNS = (
    "Started (UTC)",
    "Run",
    "Where",
    "Repo",
    "Playbook",
    "Check-ins",
    "Skills",
    "Extensions",
    "Checkpoints",
    "Steps",
    "Minutes",
    "Outcome",
    "Kyber",
)
WHERE = ("local", "cloud")
CHECKINS = ("heavy", "moderate", "none")
CHECKPOINT_TAGS = ("requirements", "design", "spec", "build", "verify", "pr")
CHECKPOINT_OUTCOMES = ("approved", "changed", "rejected")
OUTCOMES = ("pr", "done", "stopped", "abandoned")
STARTED = re.compile(r"(\d{4})-(\d{2})-\d{2}T\d{2}:\d{2}Z")
NAME = r"[a-z0-9][a-z0-9-]*"
SKILL_LIST = re.compile(rf"-|{NAME}(?:, {NAME})*")
EXTENSION_LIST = re.compile(rf"-|{NAME}/{NAME}(?:, {NAME}/{NAME})*")
CHECKPOINT_LIST = re.compile(
    rf"-|(?:{'|'.join(CHECKPOINT_TAGS)})=(?:{'|'.join(CHECKPOINT_OUTCOMES)})"
    rf"(?:, (?:{'|'.join(CHECKPOINT_TAGS)})=(?:{'|'.join(CHECKPOINT_OUTCOMES)}))*"
)
SEMVER = re.compile(r"\d+\.\d+\.\d+")

PRINCIPLES_FILE = "PRINCIPLES.md"
PRINCIPLE_LINE = re.compile(r"^- `([a-z0-9][a-z0-9-]*)`:", re.M)


def slugify(text: str, words: int = 7) -> str:
    parts = re.findall(r"[a-z0-9]+", text.lower())
    return "-".join(parts[:words]) or "entry"


def iso_date(value: object) -> str | None:
    if isinstance(value, dt.datetime):
        return None
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            dt.date.fromisoformat(value)
        except ValueError:
            return None
        return value
    return None


def sections(body: str) -> list[str]:
    return HEADING.findall(body)


def required_sections(category: object) -> tuple[str, ...]:
    if category in COST_SHAPED:
        return (HAPPENED, CAUSE, FIX)
    return (HAPPENED, WANTED)


def principle_names(text: str) -> set[str]:
    """The principle names PRINCIPLES.md defines, one `- `name`: ...` line each."""
    return set(PRINCIPLE_LINE.findall(text))


def load_principles(root: Path) -> set[str] | None:
    """Principle names from <root>/PRINCIPLES.md, or None when the file is absent."""
    try:
        return principle_names((root / PRINCIPLES_FILE).read_text(encoding="utf-8"))
    except OSError:
        return None


def validate_feedback(
    name: str, fm: dict, body: str, siblings: set[str] | None = None, principles: set[str] | None = None
) -> list[str]:
    """Errors for one feedback entry. `siblings` is every file name in feedback/, for `related`;
    `principles` is every name in PRINCIPLES.md, for `principle`."""
    errors: list[str] = []
    match = FEEDBACK_NAME.fullmatch(name)
    if not match:
        errors.append("file name must be YYYY-MM-DD-<lowercase-slug>.md")

    for key in fm:
        if key not in FEEDBACK_KEYS:
            errors.append(f"unknown key {key!r}")
    for key in REQUIRED:
        if fm.get(key) in (None, ""):
            errors.append(f"{key} is required")
    for key in STRING_KEYS:
        if key in fm and not (isinstance(fm[key], str) and fm[key].strip()):
            errors.append(f"{key} must be a non-empty string")

    date = iso_date(fm.get("date")) if "date" in fm else None
    if "date" in fm and date is None:
        errors.append("date must be YYYY-MM-DD")
    if match and date and match.group(1) != date:
        errors.append(f"date {date} does not match the file name's {match.group(1)}")

    author = fm.get("author")
    if author is not None and not (isinstance(author, str) and HANDLE.fullmatch(author)):
        errors.append(f"author must be a lowercase handle or {AGENT!r}, got {author!r}")

    def one_of(key: str, allowed: tuple[str, ...]) -> None:
        if key in fm and fm[key] not in allowed:
            errors.append(f"{key} must be one of {', '.join(allowed)}, got {fm[key]!r}")

    one_of("status", STATUSES)
    one_of("category", CATEGORIES)
    one_of("severity", SEVERITIES)
    one_of("caught-at", CATCH_STAGES)
    one_of("earliest-catch", CATCH_STAGES)
    one_of("cause", CAUSES)

    if fm.get("status") in ("addressed", "dismissed") and not fm.get("resolution"):
        errors.append(f"status {fm['status']} needs a resolution")
    if "run" in fm and isinstance(fm["run"], str) and not RUN_ID.fullmatch(fm["run"]):
        errors.append(f"run {fm['run']!r} is not a run id (YYYYMMDD-HHMMSS-xxxx)")

    category = fm.get("category")
    stages = ("caught-at", "earliest-catch")
    if category in SHIFT_LEFT:
        for key in stages:
            if key not in fm:
                errors.append(f"{category} entries need {key}")
        caught, earliest = fm.get("caught-at"), fm.get("earliest-catch")
        if caught in CATCH_STAGES and earliest in CATCH_STAGES and CATCH_STAGES.index(earliest) > CATCH_STAGES.index(caught):
            errors.append(f"earliest-catch {earliest} is later than caught-at {caught}")
    else:
        for key in stages:
            if key in fm:
                errors.append(f"{key} applies only to {' and '.join(SHIFT_LEFT)} entries")
    if category == "principle-drift" and "principle" not in fm:
        errors.append("principle-drift entries need principle (the principle broken)")
    if "principle" in fm and principles is not None and fm["principle"] not in principles:
        errors.append(f"principle {fm['principle']!r} is not a principle in {PRINCIPLES_FILE}")
    cost_keys = ("cost", "cause", "fix-target", "savings")
    if category in COST_SHAPED:
        for key in cost_keys:
            if key not in fm:
                errors.append(f"{category} entries need {key}")

    items = fm.get("items")
    if items is not None:
        if not isinstance(items, dict) or not items:
            errors.append("items must be a mapping of skill/<name>, playbook/<name> or extension/<owner>/<base> to its kyber-version")
        else:
            for key, version in items.items():
                if not (isinstance(key, str) and ITEM_KEY.fullmatch(key)):
                    errors.append(f"items key {key!r} must be skill/<name>, playbook/<name> or extension/<owner>/<base>")
                if not (isinstance(version, int) and not isinstance(version, bool) and version >= 1):
                    errors.append(f"items.{key} must be a positive integer kyber-version")

    related = fm.get("related")
    if related is not None:
        if not isinstance(related, list) or not all(isinstance(r, str) for r in related):
            errors.append("related must be a list of feedback file names")
        else:
            for ref in related:
                if ref == name:
                    errors.append("related lists the entry itself")
                elif siblings is not None and ref not in siblings:
                    errors.append(f"related names {ref}, which is not in feedback/")

    found = sections(body)
    for heading in required_sections(category):
        if heading not in found:
            errors.append(f"body needs a '## {heading}' section")
    for heading in found:
        if found.count(heading) > 1:
            errors.append(f"body has '## {heading}' more than once")
            break
    return errors


YAML_WORDS = {"true", "false", "yes", "no", "on", "off", "null", "y", "n"}


def yaml_scalar(value: object) -> str:
    if isinstance(value, (dt.date, int)) and not isinstance(value, bool):
        return str(value)
    text = str(value)
    if iso_date(text) or (re.fullmatch(r"[a-z][a-z0-9-]*", text) and text not in YAML_WORDS):
        return text
    return json.dumps(text, ensure_ascii=False)


def render_feedback(fm: dict, body_sections: dict[str, str]) -> str:
    """The text of a feedback entry: frontmatter in FEEDBACK_KEYS order, then the sections in order."""
    lines = ["---"]
    for key in FEEDBACK_KEYS:
        if key not in fm or fm[key] in (None, "", [], {}):
            continue
        value = fm[key]
        if isinstance(value, dict):
            lines.append(f"{key}:")
            lines += [f"  {k}: {yaml_scalar(v)}" for k, v in value.items()]
        elif isinstance(value, list):
            lines.append(f"{key}:")
            lines += [f"  - {yaml_scalar(v)}" for v in value]
        else:
            lines.append(f"{key}: {yaml_scalar(value)}")
    lines.append("---")
    out = "\n".join(lines) + "\n"
    for heading, text in body_sections.items():
        if text and text.strip():
            out += f"\n## {heading}\n\n{text.strip()}\n"
    return out


def _read_scalar(raw: str) -> object:
    raw = raw.strip()
    if raw.startswith('"'):
        return json.loads(raw)
    if raw.startswith("'") and raw.endswith("'") and len(raw) >= 2:
        return raw[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    date = iso_date(raw)
    return dt.date.fromisoformat(date) if date else raw


def read_entry(text: str) -> tuple[dict, str]:
    """Split a feedback entry into (frontmatter, body), standard library only.

    Reads the subset render_feedback writes: `key: scalar`, and `key:` followed
    by indented `- item` lines (a list) or `name: scalar` lines (a mapping).
    Raises ValueError on anything else.
    """
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    if not text.startswith("---\n"):
        raise ValueError("no frontmatter: file must start with a '---' line")
    end = text.find("\n---\n", 3)
    if end < 0:
        if text.endswith("\n---"):
            end = len(text) - 4
        else:
            raise ValueError("frontmatter has no closing '---' line")
    block, body = text[4:end], text[end + 5 :]
    fm: dict = {}
    current: str | None = None
    for line in block.split("\n"):
        if not line.strip():
            continue
        if not line.startswith(" "):
            key, sep, value = line.partition(":")
            if not sep or not re.fullmatch(r"[a-z][a-z0-9-]*", key):
                raise ValueError(f"cannot read frontmatter line {line!r}")
            if value.strip():
                fm[key], current = _read_scalar(value), None
            else:
                fm[key], current = None, key
            continue
        if current is None:
            raise ValueError(f"indented line {line!r} has no parent key")
        item = line.strip()
        if item.startswith("- "):
            if fm[current] is None:
                fm[current] = []
            if not isinstance(fm[current], list):
                raise ValueError(f"{current} mixes list items and keys")
            fm[current].append(_read_scalar(item[2:]))
        else:
            key, sep, value = item.partition(":")
            if not sep:
                raise ValueError(f"cannot read frontmatter line {line!r}")
            if fm[current] is None:
                fm[current] = {}
            if not isinstance(fm[current], dict):
                raise ValueError(f"{current} mixes list items and keys")
            fm[current][key.strip()] = _read_scalar(value)
    return fm, body


def usage_title(year: int, month: int) -> str:
    return f"# Usage {year:04d}-{month:02d}"


def usage_header() -> str:
    return "| " + " | ".join(USAGE_COLUMNS) + " |\n|" + "|".join(" --- " for _ in USAGE_COLUMNS) + "|"


def usage_row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def split_row(line: str) -> list[str] | None:
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        return None
    return [cell.strip() for cell in line[1:-1].split("|")]


def validate_usage_row(cells: list[str], year: int | None = None, month: int | None = None) -> list[str]:
    if len(cells) != len(USAGE_COLUMNS):
        return [f"has {len(cells)} cells, expected {len(USAGE_COLUMNS)}"]
    row = dict(zip(USAGE_COLUMNS, cells))
    errors: list[str] = []
    started = STARTED.fullmatch(row["Started (UTC)"])
    if not started:
        errors.append(f"Started {row['Started (UTC)']!r} is not YYYY-MM-DDTHH:MMZ")
    elif year is not None and (int(started.group(1)), int(started.group(2))) != (year, month):
        errors.append(f"Started {row['Started (UTC)']} is outside {year:04d}-{month:02d}")
    checks = [
        ("Run", RUN_ID.fullmatch(row["Run"]), "a run id (YYYYMMDD-HHMMSS-xxxx)"),
        ("Where", row["Where"] in WHERE, " or ".join(WHERE)),
        ("Repo", re.fullmatch(r"[A-Za-z0-9._-]+", row["Repo"]), "a repo name"),
        ("Playbook", re.fullmatch(NAME, row["Playbook"]), "a playbook name"),
        ("Check-ins", row["Check-ins"] in CHECKINS, ", ".join(CHECKINS)),
        ("Skills", SKILL_LIST.fullmatch(row["Skills"]), "'-' or skill names joined by ', '"),
        ("Extensions", EXTENSION_LIST.fullmatch(row["Extensions"]), "'-' or <owner>/<base> joined by ', '"),
        ("Checkpoints", CHECKPOINT_LIST.fullmatch(row["Checkpoints"]), "'-' or <tag>=approved|changed|rejected joined by ', '"),
        ("Steps", row["Steps"].isdigit(), "a whole number"),
        ("Minutes", row["Minutes"].isdigit(), "whole minutes"),
        ("Outcome", row["Outcome"] in OUTCOMES, ", ".join(OUTCOMES)),
        ("Kyber", SEMVER.fullmatch(row["Kyber"]), "the plugin version"),
    ]
    for column, ok, want in checks:
        if not ok:
            errors.append(f"{column} {row[column]!r} must be {want}")
    return errors


def validate_usage(name: str, text: str) -> list[str]:
    """Errors for one usage file, each prefixed with its line number."""
    match = USAGE_NAME.fullmatch(name)
    if not match:
        return ["file name must be YYYY-MM.md"]
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        return [f"month {month:02d} is not a month"]
    lines = text.splitlines()
    head = [usage_title(year, month), ""] + usage_header().splitlines()
    for i, want in enumerate(head):
        got = lines[i] if i < len(lines) else None
        if got != want:
            return [f"line {i + 1}: expected {want!r}, got {got!r}"]
    errors: list[str] = []
    runs: set[str] = set()
    for number, line in enumerate(lines[len(head):], start=len(head) + 1):
        if not line.strip():
            errors.append(f"line {number}: blank line inside the table")
            continue
        cells = split_row(line)
        if cells is None:
            errors.append(f"line {number}: not a table row")
            continue
        errors += [f"line {number}: {e}" for e in validate_usage_row(cells, year, month)]
        if len(cells) == len(USAGE_COLUMNS):
            if cells[1] in runs:
                errors.append(f"line {number}: run {cells[1]} already has a line")
            runs.add(cells[1])
    return errors
