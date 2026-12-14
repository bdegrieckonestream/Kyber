#!/usr/bin/env python3
"""The retro's helpers: collect run records, analyze feedback and usage, and write the retro's changes.

Usage:
  kyber_retro.py [--kyber DIR] [--records DIR ...] COMMAND ...
  kyber_retro.py collect [--pr URL ...] [--file PATH ...] [--search [--since YYYY-MM-DD]] [--local]
  kyber_retro.py report [--today YYYY-MM-DD] [--days 60] [--streak 5] [--format md|json]
  kyber_retro.py bottlenecks [--write] [--out PATH]
  kyber_retro.py deprecate ITEM [ITEM ...] [--today YYYY-MM-DD] [--days 60] [--reason TEXT] [--lift]
  kyber_retro.py close FILE [FILE ...] --status addressed|dismissed --resolution TEXT

Records are read from the records folders, never from the plugin: the run
block's `records` folder (KYBER_RECORDS, else the `records` config key, else
$KYBER_HOME/records), $KYBER_HOME/records, and each configured layer's records
folder. The first is where collected records and BOTTLENECKS.md go. --records
replaces that list; the first one given is then the destination. --kyber names
the base plugin (default: this script's plugin); the config resolves against it,
and its skills are the base items.

Every finding names the owner whose repo the change goes to: `base` (the Kyber
plugin), a layer by name, or `personal` (the user's own $KYBER_HOME).

- `collect` brings run records into the destination. A cloud run's files vanish
  with its VM, so its record lives only in the PR it attached to: `--pr` and
  `--file` read that Markdown, `--search` finds such PRs with `gh`. `--local`
  adds finished runs in $KYBER_HOME/runs whose usage line no records folder
  has. Runs and entries any records folder already holds are skipped, so
  collecting twice changes nothing.
- `report` prints what the retro proposes from: open feedback clustered by
  related links and fix target (bottlenecks excluded; they go to the report),
  each cluster's owner, the bottleneck summary, items unused for --days, and
  check-in loosening evidence taken only from checkpoint outcomes in usage.
- `bottlenecks` renders BOTTLENECKS.md from the open bottleneck and slow
  entries, in the slow-things shape, ranked by time lost. `--write` puts it at
  the top of the destination records folder (or --out), never in the plugin.
- `deprecate` adds `metadata.deprecated` to a base skill (`why` or
  `skill/why`) or an extension (`extension/<owner>/<base>`) in its owner's
  folder, and bumps its kyber-version. Nothing is disabled or deleted.
  `--lift` removes the tag.
- `close` sets an entry's status and resolution, in the folder it lives in.

Nothing is committed or pushed. Standard library only.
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

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kyber_config as kc  # noqa: E402
import kyber_records as kr  # noqa: E402
import kyber_run as krun  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
BOTTLENECKS = "BOTTLENECKS.md"
NOT_ENTRIES = ("README.md", BOTTLENECKS)
UNUSED_DAYS = 60
STREAK = 5
SEVERITY_RANK = {s: i for i, s in enumerate(kr.SEVERITIES)}
LOOSER = {"heavy": "moderate", "moderate": "none"}
UNASSIGNED = "unassigned"
BASE_NAMES = ("base", "kyber")
UNUSED_TAG = re.compile(r"(\d{4}-\d{2}-\d{2}): unused\b")
DEPRECATED_LINE = re.compile(r'^\s+deprecated:\s*"(.*)"\s*$', re.M)
DURATION = re.compile(
    r"(\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*(\d+(?:\.\d+)?))?\+?\s*(seconds?|secs?|s|minutes?|mins?|hours?|hrs?|h)\b", re.I
)
RUN_HEADING = re.compile(r"^# Run (\d{8}-\d{6}-[0-9a-f]{4})[ \t]*$", re.M)
EMBEDDED = re.compile(
    rf"<summary>feedback/([^<]+\.md)</summary>\s*{krun.ENTRY_FENCE}markdown\n(.*?)\n{krun.ENTRY_FENCE}[ \t]*$", re.S | re.M
)


class RetroError(Exception):
    pass


def today_utc() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


# Where records live and who owns what


def git(folder: Path, *args: str) -> str | None:
    if not folder.is_dir():
        return None
    try:
        result = subprocess.run(["git", *args], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    except OSError:
        return None
    return result.stdout.strip() or None if result.returncode == 0 else None


def owner_info(path: Path) -> dict:
    return {"path": str(path), "repo": git(path, "rev-parse", "--show-toplevel"), "remote": git(path, "remote", "get-url", "origin")}


def inside(path: Path, folder: Path) -> bool:
    path, folder = path.resolve(), folder.resolve()
    return path == folder or folder in path.parents


def context(plugin: Path, records: list[Path] | None = None) -> dict:
    """The resolved config's layers, extensions and disabled skills, the records folders, and each owner's folder."""
    home = krun.kyber_home()
    try:
        run = kc.resolve(plugin, home, None)
    except (kc.ConfigError, OSError, KeyError) as exc:
        raise RetroError(f"can't resolve Kyber's config: {exc}") from exc
    layer_records = {Path(layer["records"]).resolve(): layer["name"] for layer in run["layers"] if layer["records"]}
    if records:
        folders = list(records)
    else:
        env = os.environ.get("KYBER_RECORDS")
        folders = [Path(env) if env else Path(run["records"]), home / "records", *map(Path, layer_records)]
    sources, seen_paths = [], set()
    for folder in folders:
        resolved = folder.expanduser().resolve()
        if resolved in seen_paths:
            continue
        seen_paths.add(resolved)
        label = layer_records.get(resolved) or (kc.PERSONAL if inside(resolved, home) else "records")
        sources.append({"path": resolved, "label": label})
    owners = {kc.BASE: owner_info(plugin), kc.PERSONAL: owner_info(home)}
    for layer in run["layers"]:
        owners[layer["name"]] = owner_info(Path(layer["path"]))
    return {
        "plugin": plugin,
        "home": home,
        "sources": sources,
        "destination": sources[0]["path"],
        "owners": owners,
        "layers": [layer["name"] for layer in run["layers"]],
        "extensions": run["extensions"],
        "disabled": set(run["disabled"]["skills"]),
        "checkins": run["checkins"],
    }


def entry_key(fm: dict) -> tuple:
    return tuple(str(fm.get(k)) for k in ("title", "date", "run", "author"))


def load_entries(sources: list[dict]) -> list[dict]:
    """Every feedback entry in the records folders; an entry copied into two folders counts once."""
    entries, keys = [], set()
    for source in sources:
        folder = source["path"] / "feedback"
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            if path.name in NOT_ENTRIES:
                continue
            fm, body = kr.read_entry(path.read_text(encoding="utf-8"))
            if entry_key(fm) in keys:
                continue
            keys.add(entry_key(fm))
            entries.append({"name": path.name, "path": path, "source": source["label"], "fm": fm, "body": body})
    return entries


def load_usage(sources: list[dict]) -> list[dict]:
    rows: dict[str, dict] = {}
    for source in sources:
        folder = source["path"] / "usage"
        for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
            if path.name == "README.md":
                continue
            for line in path.read_text(encoding="utf-8").splitlines()[4:]:
                cells = kr.split_row(line)
                if cells and not kr.validate_usage_row(cells):
                    rows.setdefault(cells[1], dict(zip(kr.USAGE_COLUMNS, cells)))
    return sorted(rows.values(), key=lambda r: (r["Started (UTC)"], r["Run"]))


def row_date(row: dict) -> dt.date:
    return dt.date.fromisoformat(row["Started (UTC)"][:10])


def row_extensions(row: dict) -> set[str]:
    return {e for e in row["Extensions"].split(", ") if e != "-"}


def row_skills(row: dict) -> set[str]:
    skills = {s for s in row["Skills"].split(", ") if s != "-"}
    return skills | {e.split("/", 1)[1] for e in row_extensions(row)}


def row_checkpoints(row: dict) -> dict[str, str]:
    if row["Checkpoints"] == "-":
        return {}
    return dict(pair.split("=", 1) for pair in row["Checkpoints"].split(", "))


def section(body: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    return match.group(1) if match else ""


def seen(entry: dict) -> int:
    """The entry plus each repeat folded into its What happened section."""
    return 1 + section(entry["body"], kr.HAPPENED).count("**Update, ")


def cost_minutes(cost: object) -> float | None:
    """Minutes per occurrence from a cost like "~74 s", "36-69 s" or "About 24 min"; None when it names no duration."""
    if not isinstance(cost, str) or cost.lower().startswith("unmeasured"):
        return None
    match = DURATION.search(cost)
    if not match:
        return None
    low = float(match.group(1))
    high = float(match.group(2)) if match.group(2) else low
    unit = match.group(3).lower()
    scale = 1 / 60 if unit.startswith("s") else 60 if unit.startswith("h") else 1
    return (low + high) / 2 * scale


def format_minutes(value: float | None) -> str:
    if value is None:
        return "unmeasured"
    if value < 1:
        return f"{round(value * 60)} s"
    if value < 60:
        return f"{value:.1f} min".replace(".0 min", " min")
    return f"{value / 60:.1f} h"


def cell(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ") if text not in (None, "") else "-"


# Clusters


def area(fm: dict) -> str | None:
    if fm.get("fix-target"):
        return "fix target: " + str(fm["fix-target"]).split(":", 1)[0].strip().lower()
    if fm.get("category") == "principle-drift" and fm.get("principle"):
        return f"principle: {fm['principle']}"
    return None


def area_label(fm: dict) -> str:
    if fm.get("fix-target"):
        return str(fm["fix-target"]).split(":", 1)[0].strip()
    return f"principle {fm['principle']}"


def named_owner(fix_target: object, layers: list[str]) -> str | None:
    """The owner a fix target's first word names: base (or kyber), personal, or a layer."""
    if not fix_target:
        return None
    word = re.split(r"[\s/:]+", str(fix_target).strip().lower(), maxsplit=1)[0]
    if word in BASE_NAMES:
        return kc.BASE
    return word if word == kc.PERSONAL or word in layers else None


def item_owner(key: str) -> str:
    return key.split("/")[1] if key.startswith("extension/") else kc.BASE


def owners_of(group: list[dict], layers: list[str]) -> tuple[list[str], str]:
    """Whose repo a cluster's change goes to, and why: a fix target naming an owner, else the owners of
    its extension items, else base when it names any item. Empty when nothing says."""
    named = {o for o in (named_owner(e["fm"].get("fix-target"), layers) for e in group) if o}
    if named:
        return sorted(named), "fix target names it"
    items = [k for e in group for k in (e["fm"].get("items") or {})]
    extensions = {item_owner(k) for k in items if k.startswith("extension/")}
    if extensions:
        return sorted(extensions), "extension items in play"
    if items:
        return [kc.BASE], "base items in play"
    return [], "no item or fix target names an owner"


def clusters(entries: list[dict], layers: list[str] | None = None) -> list[dict]:
    """Open entries outside `bottleneck`, grouped by related links and by the place their fix would go."""
    members = [e for e in entries if e["fm"].get("status") == "open" and e["fm"].get("category") != "bottleneck"]
    index = {str(e["path"]): i for i, e in enumerate(members)}
    parent = list(range(len(members)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        parent[find(a)] = find(b)

    by_area: dict[str, int] = {}
    for i, entry in enumerate(members):
        for ref in entry["fm"].get("related") or []:
            target = str(entry["path"].parent / ref)
            if target in index:
                union(i, index[target])
        key = area(entry["fm"])
        if key:
            if key in by_area:
                union(i, by_area[key])
            by_area.setdefault(key, i)

    groups: dict[int, list[dict]] = {}
    for i, entry in enumerate(members):
        groups.setdefault(find(i), []).append(entry)

    out = []
    for group in groups.values():
        group.sort(key=lambda e: (-SEVERITY_RANK[e["fm"]["severity"]], e["name"]))
        labels: dict[str, str] = {}
        for e in group:
            if area(e["fm"]):
                labels.setdefault(area(e["fm"]), area_label(e["fm"]))
        areas = [labels[k] for k in sorted(labels)]
        items: dict[str, int] = {}
        for e in group:
            for key, version in (e["fm"].get("items") or {}).items():
                items[key] = max(version, items.get(key, 0))
        owners, why = owners_of(group, layers or [])
        out.append(
            {
                "label": areas[0] if len(areas) == 1 else str(group[0]["fm"]["title"]),
                "severity": group[0]["fm"]["severity"],
                "agent_only": all(e["fm"]["author"] == kr.AGENT for e in group),
                "items": items,
                "owners": owners,
                "owner_reason": why,
                "entries": [
                    {
                        "name": e["name"],
                        "path": str(e["path"]),
                        "source": e["source"],
                        "title": e["fm"]["title"],
                        "category": e["fm"]["category"],
                        "severity": e["fm"]["severity"],
                        "author": e["fm"]["author"],
                        "fix-target": e["fm"].get("fix-target"),
                        "caught-at": e["fm"].get("caught-at"),
                        "earliest-catch": e["fm"].get("earliest-catch"),
                        "principle": e["fm"].get("principle"),
                    }
                    for e in group
                ],
            }
        )
    out.sort(key=lambda c: (-SEVERITY_RANK[c["severity"]], -len(c["entries"]), c["label"]))
    for n, c in enumerate(out, start=1):
        c["id"] = f"C{n}"
    return out


# Bottleneck report


def bottleneck_rows(entries: list[dict], category: str) -> list[dict]:
    rows = []
    for e in entries:
        fm = e["fm"]
        if fm.get("status") != "open" or fm.get("category") != category:
            continue
        per = cost_minutes(fm.get("cost"))
        count = seen(e)
        rows.append(
            {
                "name": e["name"],
                "path": str(e["path"]),
                "title": fm["title"],
                "severity": fm["severity"],
                "cost": fm.get("cost"),
                "cause": fm.get("cause"),
                "fix-target": fm.get("fix-target"),
                "savings": fm.get("savings"),
                "seen": count,
                "lost": per * count if per is not None else None,
            }
        )
    rows.sort(key=lambda r: (r["lost"] is None, -(r["lost"] or 0), -SEVERITY_RANK[r["severity"]], r["name"]))
    return rows


def render_bottlenecks(entries: list[dict], folder: Path) -> str:
    """The report, with each entry linked relative to `folder`, where the report is written."""
    lines = [
        "# Bottleneck report",
        "",
        "Generated by Kyber's `kyber_retro.py bottlenecks --write` from the open `bottleneck` and `slow` entries in "
        "the records folders; the retro regenerates it, so don't edit it by hand. Each row is in the "
        "slow-things shape: observed cost, measured or suspected cause, fix target and expected savings. **Seen** "
        "counts the entry plus each repeat folded into it. **Time lost** is the cost per occurrence times Seen, "
        "when the cost names a duration (a range counts as its midpoint); otherwise it's unmeasured.",
    ]
    parts = (
        ("bottleneck", "Infrastructure outside Kyber", "Bottlenecks Kyber doesn't fix itself: take these to whoever owns that infrastructure."),
        ("slow", "Kyber's own process", "Slow steps inside Kyber's process; the retro proposes their fixes."),
    )
    for category, heading, intro in parts:
        rows = bottleneck_rows(entries, category)
        measured = [r["lost"] for r in rows if r["lost"] is not None]
        lines += [
            "",
            f"## {heading}",
            "",
            f"{intro} {len(rows)} open entr{'y' if len(rows) == 1 else 'ies'}; "
            f"{format_minutes(sum(measured)) if measured else 'no'} measured time lost across {len(measured)}, "
            f"{len(rows) - len(measured)} unmeasured.",
        ]
        if not rows:
            continue
        lines += [
            "",
            "| # | Entry | Observed cost | Cause | Fix target | Expected savings | Seen | Time lost | Severity |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for n, r in enumerate(rows, start=1):
            lines.append(
                f"| {n} | [{cell(r['title'])}]({Path(os.path.relpath(r['path'], folder)).as_posix()}) | {cell(r['cost'])} | {cell(r['cause'])} | "
                f"{cell(r['fix-target'])} | {cell(r['savings'])} | {r['seen']} | {format_minutes(r['lost'])} | {r['severity']} |"
            )
    return "\n".join(lines) + "\n"


# Unused skills


def frontmatter_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    end = text.find("\n---", 3)
    return text[: end + 1] if text.startswith("---") and end > 0 else ""


def deprecated_tag(path: Path) -> str | None:
    match = DEPRECATED_LINE.search(frontmatter_text(path))
    return json.loads(f'"{match.group(1)}"') if match else None


def routers(plugin: Path) -> set[str]:
    return {"kyber"} | {p.parent.name for p in (plugin / "skills").glob("*/playbooks")}


def git_added(path: Path) -> dt.date | None:
    dates = (git(path.parent, "log", "--diff-filter=A", "--format=%cs", "--", path.name) or "").split()
    return dt.date.fromisoformat(dates[-1]) if dates else None


def tracked_items(ctx: dict) -> list[dict]:
    """Base skills (routers left out) and the extensions this config resolves, each with its owner and file."""
    plugin = ctx["plugin"]
    items = [
        {"item": f"skill/{p.parent.name}", "owner": kc.BASE, "path": p, "disabled": p.parent.name in ctx["disabled"]}
        for p in sorted((plugin / "skills").glob("*/SKILL.md"))
        if p.parent.name not in routers(plugin)
    ]
    for base, ext in sorted(ctx["extensions"].items()):
        items.append({"item": f"extension/{ext['layer']}/{base}", "owner": ext["layer"], "path": Path(ext["path"]), "disabled": base in ctx["disabled"]})
    return items


def unused(ctx: dict, rows: list[dict], today: dt.date, days: int) -> dict:
    """Items no /kyber run loaded in the last `days`, and unused-tagged items used since their tag.

    Only judged once usage reaches back `days`, and only for items that have existed that long. A base
    skill counts as loaded when an extension of it was; an extension counts only under its own owner."""
    cutoff = today - dt.timedelta(days=days)
    since = row_date(rows[0]) if rows else None
    enough = since is not None and since <= cutoff
    last: dict[str, dt.date] = {}

    def saw(key: str, day: dt.date) -> None:
        last[key] = max(last.get(key, day), day)

    for row in rows:
        for skill in row_skills(row):
            saw(f"skill/{skill}", row_date(row))
        for ext in row_extensions(row):
            saw(f"extension/{ext}", row_date(row))
    candidates, lift = [], []
    for item in tracked_items(ctx):
        key, path = item["item"], item["path"]
        found = {"item": key, "owner": item["owner"], "path": str(path)}
        tag = deprecated_tag(path)
        if tag:
            tagged = UNUSED_TAG.match(tag)
            if tagged and key in last and last[key] >= dt.date.fromisoformat(tagged.group(1)):
                lift.append({**found, "tag": tag, "last_used": last[key].isoformat()})
            continue
        if item["disabled"] or not enough:
            continue
        added = git_added(path)
        if added and added > cutoff:
            continue
        if key not in last or last[key] < cutoff:
            candidates.append({**found, "last_used": last[key].isoformat() if key in last else None})
    return {
        "days": days,
        "cutoff": cutoff.isoformat(),
        "usage_since": since.isoformat() if since else None,
        "enough_history": enough,
        "candidates": candidates,
        "lift": lift,
    }


def unused_reason(today: dt.date, days: int, last_used: str | None, since: str | None) -> str:
    seen_text = f"last loaded by a /kyber run on {last_used}" if last_used else f"no /kyber run loaded it since usage began on {since}"
    return f"{today.isoformat()}: unused for {days} days; {seen_text}. It stays installed and enabled until someone removes it"


def set_deprecated(path: Path, value: str | None) -> tuple[int, int]:
    """Set or clear metadata.deprecated in a SKILL.md and bump its kyber-version. Returns (old, new)."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise RetroError(f"{path} has no frontmatter")
    end = lines.index("---", 1)
    try:
        meta = lines.index("metadata:", 1, end)
    except ValueError:
        raise RetroError(f"{path} has no top-level metadata block") from None
    stop = next((i for i in range(meta + 1, end) if lines[i] and not lines[i].startswith(" ")), end)
    version_at = next((i for i in range(meta + 1, stop) if re.match(r'\s+kyber-version:\s*"\d+"\s*$', lines[i])), None)
    if version_at is None:
        raise RetroError(f"{path} has no quoted metadata.kyber-version")
    indent, old = re.match(r'(\s+)kyber-version:\s*"(\d+)"', lines[version_at]).groups()
    new = int(old) + 1
    block = [line for line in lines[meta + 1 : stop] if not line.startswith(f"{indent}deprecated:")]
    at = next(i for i, line in enumerate(block) if line.startswith(f"{indent}kyber-version:"))
    block[at] = f'{indent}kyber-version: "{new}"'
    if value:
        block.insert(at + 1, f"{indent}deprecated: {json.dumps(value)}")
    path.write_text("\n".join(lines[: meta + 1] + block + lines[stop:]), encoding="utf-8")
    return int(old), new


# Check-in loosening


def loosening(rows: list[dict], streak: int) -> list[dict]:
    """Per check-in level that runs used, each stopping checkpoint's run of unchanged approvals, newest first.

    Only checkpoint outcomes in usage count: a stop approved unchanged extends the run, `changed` or
    `rejected` ends it, and a run where the checkpoint didn't stop says nothing about it."""
    out = []
    for level, stops in kc.STOPS.items():
        level_rows = [r for r in rows if r["Check-ins"] == level]
        if not stops or not level_rows:
            continue
        checkpoints = []
        for tag in stops:
            outcomes = [row_checkpoints(r)[tag] for r in level_rows if tag in row_checkpoints(r)]
            run = 0
            for outcome in reversed(outcomes):
                if outcome != "approved":
                    break
                run += 1
            checkpoints.append(
                {"tag": tag, "streak": run, "stops": len(outcomes), "recent": outcomes[-streak:], "candidate": run >= streak}
            )
        every = all(c["candidate"] for c in checkpoints)
        out.append(
            {"level": level, "runs": len(level_rows), "checkpoints": checkpoints, "propose_level": LOOSER[level] if every else None}
        )
    return out


# Report


def proposals(groups: list[dict], found: dict, levels: list[dict], owners: dict) -> dict:
    """What the retro would propose, grouped by the owner whose repo it goes to."""
    out: dict[str, dict] = {}

    def slot(owner: str) -> dict:
        info = owners.get(owner)
        return out.setdefault(
            owner, {"folder": info["path"] if info else None, "repo": info["repo"] if info else None, "clusters": [], "deprecate": [], "lift": [], "checkins": None}
        )

    for c in groups:
        for owner in c["owners"] or [UNASSIGNED]:
            slot(owner)["clusters"].append(c["id"])
    for c in found["candidates"]:
        slot(c["owner"])["deprecate"].append(c["item"])
    for c in found["lift"]:
        slot(c["owner"])["lift"].append(c["item"])
    for level in levels:
        if level["propose_level"]:
            slot(kc.PERSONAL)["checkins"] = level["propose_level"]
    return dict(sorted(out.items(), key=lambda kv: (kv[0] == UNASSIGNED, kv[0] != kc.BASE, kv[0])))


def build_report(ctx: dict, today: dt.date, days: int, streak: int) -> dict:
    entries, rows = load_entries(ctx["sources"]), load_usage(ctx["sources"])
    bottlenecks = bottleneck_rows(entries, "bottleneck")
    groups = clusters(entries, ctx["layers"])
    found = unused(ctx, rows, today, days)
    levels = loosening(rows, streak)
    return {
        "today": today.isoformat(),
        "records": [{"path": str(s["path"]), "label": s["label"]} for s in ctx["sources"]],
        "destination": str(ctx["destination"]),
        "owners": ctx["owners"],
        "open": sum(1 for e in entries if e["fm"].get("status") == "open"),
        "clusters": groups,
        "bottlenecks": {
            "open": len(bottlenecks),
            "measured_minutes": sum(r["lost"] for r in bottlenecks if r["lost"] is not None),
            "top": bottlenecks[:5],
        },
        "unused": found,
        "loosening": {"streak": streak, "checkins": ctx["checkins"], "levels": levels},
        "proposals": proposals(groups, found, levels, ctx["owners"]),
        "usage_rows": len(rows),
    }


def owner_text(owner: str, owners: dict) -> str:
    if owner == UNASSIGNED:
        return "unassigned (pick the owner in the proposal)"
    info = owners.get(owner)
    if not info:
        return f"`{owner}` (not a loaded layer; add it to `layers` to edit it)"
    where = info["repo"] or f"{info['path']}, not a git repo"
    return f"`{owner}` ({where})"


def render_report(report: dict) -> str:
    lines = [f"# Retro report, {report['today']}", "", "Records read from:", ""]
    lines += [f"- {r['path']} ({r['label']})" for r in report["records"]]
    lines += ["", f"Collected records and `{BOTTLENECKS}` go to {report['destination']}.", ""]
    groups = report["clusters"]
    owners = report["owners"]
    in_clusters = sum(len(c["entries"]) for c in groups)
    lines += [
        "## Open feedback, clustered",
        "",
        f"{report['open']} open entries; {in_clusters} outside `bottleneck` fall into {len(groups)} clusters "
        "(related links, then the place the fix goes). Merge or split them by root cause before proposing.",
    ]
    for c in groups:
        who = ", agent-written only" if c["agent_only"] else ""
        lines += [
            "",
            f"### {c['id']}: {c['label']} ({c['severity']}, {len(c['entries'])} entr{'y' if len(c['entries']) == 1 else 'ies'}{who})",
            "",
            "Owner: " + (", ".join(owner_text(o, owners) for o in c["owners"]) or owner_text(UNASSIGNED, owners)) + f"; {c['owner_reason']}.",
            "",
            "| Entry | Records | Category | Severity | Author | Fix target |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for e in c["entries"]:
            lines.append(
                f"| `{e['name']}` | {e['source']} | {e['category']} | {e['severity']} | {e['author']} | {cell(e['fix-target'])} |"
            )
        for e in c["entries"]:
            if e["caught-at"] and e["earliest-catch"] and e["caught-at"] != e["earliest-catch"]:
                lines.append(f"\nShift left: `{e['name']}` was caught at {e['caught-at']}; {e['earliest-catch']} could have caught it.")
        if c["items"]:
            lines.append("\nItems in play: " + ", ".join(f"`{k}` v{v}" for k, v in sorted(c["items"].items())))

    b = report["bottlenecks"]
    lines += [
        "",
        "## Bottlenecks",
        "",
        f"{b['open']} open `bottleneck` entries, {format_minutes(b['measured_minutes'] or None)} measured time lost. "
        f"They go to `{BOTTLENECKS}` in the records folder, not into any PR's changes.",
    ]
    for r in b["top"]:
        lines.append(f"- {format_minutes(r['lost'])}: {r['title']} (`{r['name']}`, seen {r['seen']})")

    u = report["unused"]
    lines += ["", f"## Items unused for {u['days']} days", ""]
    if not u["enough_history"]:
        since = u["usage_since"] or "no usage lines yet"
        lines.append(f"Not judged: usage must reach back to {u['cutoff']} (it starts at {since}).")
    elif u["candidates"]:
        lines.append("Tag each deprecated in its owner's repo with `kyber_retro.py deprecate`; nothing is disabled or deleted:")
        lines += [f"- `{c['item']}` ({c['owner']}), last used {c['last_used'] or 'never'}" for c in u["candidates"]]
    else:
        lines.append("None.")
    if u["lift"]:
        lines.append("\nUsed again since their unused tag; lift it with `deprecate --lift`:")
        lines += [f"- `{c['item']}` ({c['owner']}), used {c['last_used']} (tag: {c['tag']})" for c in u["lift"]]

    lo = report["loosening"]
    lines += [
        "",
        "## Check-in loosening evidence",
        "",
        f"From checkpoint outcomes in usage only ({report['usage_rows']} rows). A checkpoint is a candidate after "
        f"{lo['streak']} unchanged approvals in a row at one level. Check-ins are the user's own setting "
        f"(now `{lo['checkins']}`), so a loosening goes to their config, never to a layer or the base defaults.",
    ]
    if not lo["levels"]:
        lines.append("\nNo runs at a level that stops.")
    for level in lo["levels"]:
        lines += [
            "",
            f"**{level['level']}** ({level['runs']} runs)"
            + (f": every stop qualifies; propose `checkins: {level['propose_level']}`." if level["propose_level"] else ""),
            "",
            "| Checkpoint | Unchanged approvals in a row | Stops | Recent outcomes | Candidate |",
            "| --- | --- | --- | --- | --- |",
        ]
        for c in level["checkpoints"]:
            lines.append(
                f"| {c['tag']} | {c['streak']} | {c['stops']} | {', '.join(c['recent']) or '-'} | {'yes' if c['candidate'] else 'no'} |"
            )

    lines += ["", "## Proposals by owner", "", "One change set, and one draft PR when it's a git repo, per owner:"]
    if not report["proposals"]:
        lines.append("\nNothing to propose.")
    for owner, p in report["proposals"].items():
        parts = []
        if p["clusters"]:
            parts.append("clusters " + ", ".join(p["clusters"]))
        if p["deprecate"]:
            parts.append("tag " + ", ".join(f"`{i}`" for i in p["deprecate"]))
        if p["lift"]:
            parts.append("lift " + ", ".join(f"`{i}`" for i in p["lift"]))
        if p["checkins"]:
            parts.append(f"`checkins: {p['checkins']}`")
        lines.append(f"- {owner_text(owner, owners)}: " + "; ".join(parts))
    return "\n".join(lines) + "\n"


# Collect


def parse_run_texts(text: str) -> list[dict]:
    """Run records in a PR body or comment: each one's usage row and embedded feedback entries."""
    text = text.replace("\r\n", "\n")
    heads = list(RUN_HEADING.finditer(text))
    runs = []
    for i, head in enumerate(heads):
        chunk = text[head.end() : heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        usage = None
        after = section(chunk, "Usage line")
        for line in after.splitlines():
            if line.strip().startswith("|"):
                usage = kr.split_row(line)
                break
        runs.append({"run": head.group(1), "usage": usage, "feedback": EMBEDDED.findall(chunk)})
    return runs


def gh(*args: str) -> str:
    try:
        result = subprocess.run(["gh", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")
    except OSError as exc:
        raise RetroError(f"gh is not available: {exc}") from exc
    if result.returncode != 0:
        raise RetroError(f"gh {' '.join(args[:2])} failed: {result.stderr.strip()}")
    return result.stdout


def search_prs(since: str | None) -> list[str]:
    args = ["search", "prs", f'"{krun.RUN_MARKER.split(".")[0]}"', "--json", "url", "--limit", "200"]
    if since:
        args += ["--updated", f">={since}"]
    return [pr["url"] for pr in json.loads(gh(*args))]


def pr_texts(url: str) -> list[str]:
    data = json.loads(gh("pr", "view", url, "--json", "body,comments"))
    return [data.get("body") or ""] + [c.get("body") or "" for c in data.get("comments") or []]


def known_runs(sources: list[dict]) -> set[str]:
    return {r["Run"] for r in load_usage(sources)}


def add_usage(ctx: dict, cells: list[str] | None, log: list[str]) -> None:
    if not cells:
        return
    errors = kr.validate_usage_row(cells)
    if errors:
        log.append(f"usage row for {cells[1] if len(cells) > 1 else '?'} rejected: {'; '.join(errors)}")
        return
    if cells[1] in known_runs(ctx["sources"]):
        log.append(f"usage {cells[1]}: already in a records folder")
        return
    path = krun.append_usage_row(ctx["destination"], cells)
    log.append(f"usage {cells[1]}: appended to {path}")


def add_feedback(ctx: dict, name: str, text: str, log: list[str]) -> None:
    folder = ctx["destination"] / "feedback"
    try:
        fm, body = kr.read_entry(text)
    except ValueError as exc:
        log.append(f"feedback {name}: unreadable ({exc})")
        return
    if not kr.FEEDBACK_NAME.fullmatch(name):
        log.append(f"feedback {name}: not a feedback file name")
        return
    held = next((e for e in load_entries(ctx["sources"]) if entry_key(e["fm"]) == entry_key(fm)), None)
    if held:
        log.append(f"feedback {name}: already in a records folder as {held['path']}")
        return
    target = name
    n = 2
    while (folder / target).exists():
        target = f"{name[:-3]}-{n}.md"
        n += 1
    siblings = {p.name for p in folder.glob("*.md")} | {target} if folder.is_dir() else {target}
    dropped = [r for r in fm.get("related") or [] if r not in siblings]
    if dropped:
        fm["related"] = [r for r in fm["related"] if r in siblings]
        text = kr.render_feedback(fm, {}) + body
    errors = kr.validate_feedback(target, fm, body, siblings, kr.load_principles(ctx["plugin"]))
    if errors:
        log.append(f"feedback {name}: rejected: {'; '.join(errors)}")
        return
    folder.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
    (folder / target).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    note = f" (dropped related {', '.join(dropped)}, not in that folder)" if dropped else ""
    log.append(f"feedback {name}: wrote {folder / target}{note}")


def collect_text(ctx: dict, text: str, source: str, log: list[str]) -> int:
    runs = parse_run_texts(text)
    for run in runs:
        log.append(f"run {run['run']} from {source}")
        add_usage(ctx, run["usage"], log)
        for name, entry in run["feedback"]:
            add_feedback(ctx, name, entry, log)
    return len(runs)


def collect_local(ctx: dict, log: list[str]) -> None:
    for path in sorted((ctx["home"] / "runs").glob("*.json")):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            log.append(f"{path.name}: not JSON")
            continue
        if run.get("ended") and run["id"] not in known_runs(ctx["sources"]):
            add_usage(ctx, krun.usage_cells(run), log)


def collect(ctx: dict, args: argparse.Namespace) -> str:
    log: list[str] = []
    urls = list(args.pr or [])
    if args.search:
        urls += [u for u in search_prs(args.since) if u not in urls]
    for url in urls:
        try:
            found = sum(collect_text(ctx, text, url, log) for text in pr_texts(url))
        except RetroError as exc:
            log.append(f"{url}: {exc}")
            continue
        if not found:
            log.append(f"{url}: no run record")
    for path in args.file or []:
        if not collect_text(ctx, path.read_text(encoding="utf-8"), str(path), log):
            log.append(f"{path}: no run record")
    if args.local:
        collect_local(ctx, log)
    return "\n".join(log) + "\n" if log else "nothing to collect\n"


# Bottleneck report file


def bottlenecks_path(ctx: dict, out: Path | None) -> Path:
    path = (out or ctx["destination"] / BOTTLENECKS).expanduser().resolve()
    if inside(path, ctx["plugin"]):
        raise RetroError(f"{path} is inside the plugin; {BOTTLENECKS} goes in a records folder (or pass --out)")
    return path


# Close


def close(ctx: dict, args: argparse.Namespace) -> list[Path]:
    done = []
    for path in args.files:
        if not path.is_file():
            raise RetroError(f"{path} does not exist")
        fm, body = kr.read_entry(path.read_text(encoding="utf-8"))
        fm["status"], fm["resolution"] = args.status, args.resolution
        siblings = {p.name for p in path.parent.glob("*.md")}
        errors = kr.validate_feedback(path.name, fm, body, siblings, kr.load_principles(ctx["plugin"]))
        if errors:
            raise RetroError(f"{path.name} would be invalid: {'; '.join(errors)}")
        path.write_text(kr.render_feedback(fm, {}) + body, encoding="utf-8")
        done.append(path)
    return done


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kyber", type=Path, default=PLUGIN_ROOT, help="the base Kyber plugin (default: this script's plugin)")
    parser.add_argument("--records", type=Path, action="append", help="a records folder to read; replaces the configured ones, first is the destination")
    sub = parser.add_subparsers(dest="command", required=True)  # pragma: allowlist secret

    p = sub.add_parser("collect")
    p.add_argument("--pr", action="append", help="a PR URL whose body or comments hold run records (uses gh)")
    p.add_argument("--file", action="append", type=Path, help="a Markdown file holding run records")
    p.add_argument("--search", action="store_true", help="find PRs carrying run records with gh search")  # pragma: allowlist secret
    p.add_argument("--since", help="with --search, PRs updated on or after YYYY-MM-DD")
    p.add_argument("--local", action="store_true", help="also add finished runs in $KYBER_HOME/runs")  # pragma: allowlist secret

    p = sub.add_parser("report")
    p.add_argument("--today", type=dt.date.fromisoformat)
    p.add_argument("--days", type=int, default=UNUSED_DAYS)
    p.add_argument("--streak", type=int, default=STREAK)
    p.add_argument("--format", choices=("md", "json"), default="md")

    p = sub.add_parser("bottlenecks")
    p.add_argument("--write", action="store_true", help=f"write {BOTTLENECKS} instead of printing")  # pragma: allowlist secret
    p.add_argument("--out", type=Path, help=f"where --write puts it (default: <destination records>/{BOTTLENECKS})")

    p = sub.add_parser("deprecate")
    p.add_argument("items", nargs="+", help="a base skill (why, skill/why) or extension/<owner>/<base>")
    p.add_argument("--today", type=dt.date.fromisoformat)
    p.add_argument("--days", type=int, default=UNUSED_DAYS)
    p.add_argument("--reason", help="tag an item that isn't unused; the text after the date")
    p.add_argument("--lift", action="store_true", help="remove the deprecated tag")  # pragma: allowlist secret

    p = sub.add_parser("close")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--status", choices=("addressed", "dismissed"), required=True)  # pragma: allowlist secret
    p.add_argument("--resolution", required=True)  # pragma: allowlist secret

    args = parser.parse_args(argv)
    try:
        ctx = context(args.kyber.resolve(), args.records)
        if args.command == "collect":
            print(collect(ctx, args), end="")
        elif args.command == "report":
            report = build_report(ctx, args.today or today_utc(), args.days, args.streak)
            print(json.dumps(report, indent=2) if args.format == "json" else render_report(report), end="" if args.format == "md" else "\n")
        elif args.command == "bottlenecks":
            path = bottlenecks_path(ctx, args.out)
            text = render_bottlenecks(load_entries(ctx["sources"]), path.parent)
            if args.write:
                path.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
                path.write_text(text, encoding="utf-8")
                print(path)
            else:
                print(text, end="")
        elif args.command == "deprecate":
            print(deprecate(ctx, args), end="")
        else:
            for path in close(ctx, args):
                print(path)
    except (RetroError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def item_key(name: str) -> str:
    return name if name.startswith(("skill/", "extension/")) else f"skill/{name}"


def changelog_name(key: str) -> str:
    kind, name = key.split("/", 1)
    return f"{kind} `{name}`"


def deprecate(ctx: dict, args: argparse.Namespace) -> str:
    """Tag or lift each item in its owner's folder; prints, per owner, the CHANGELOG lines for that repo."""
    today = args.today or today_utc()
    found = unused(ctx, load_usage(ctx["sources"]), today, args.days)
    candidates = {c["item"]: c for c in found["candidates"]}
    items = {i["item"]: i for i in tracked_items(ctx)}
    changes: dict[str, list[str]] = {}
    for name in args.items:
        key = item_key(name)
        if key not in items or not items[key]["path"].is_file():
            raise RetroError(f"no {key} in the base skills or the extensions this config resolves")
        path, owner = items[key]["path"], items[key]["owner"]
        if args.lift:
            if not deprecated_tag(path):
                raise RetroError(f"{key} has no deprecated tag")
            old, new = set_deprecated(path, None)
            line = f"- {changelog_name(key)} v{old} → v{new}: deprecated tag lifted; /kyber runs use it again."
        else:
            if deprecated_tag(path):
                raise RetroError(f"{key} is already tagged deprecated")
            if args.reason:
                value = f"{today.isoformat()}: {args.reason}"
            elif key in candidates:
                value = unused_reason(today, args.days, candidates[key]["last_used"], found["usage_since"])
            else:
                raise RetroError(f"{key} is not unused for {args.days} days; pass --reason to tag it anyway")
            old, new = set_deprecated(path, value)
            line = f"- {changelog_name(key)} v{old} → v{new}: tagged deprecated ({value.split(': ', 1)[1]}). Nothing is disabled or deleted."
        changes.setdefault(owner, []).append(f"{line}\n  ({path})")
    out = []
    for owner, lines in changes.items():
        info = ctx["owners"].get(owner, {})
        out.append(f"{owner} ({info.get('repo') or info.get('path') or 'unknown folder'}), CHANGELOG lines:")
        out += lines
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    sys.exit(main())
