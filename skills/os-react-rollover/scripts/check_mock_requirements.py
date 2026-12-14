"""Self-check a Stage 2 mock package and render 02-mock-requirements.md from requirements.yaml.

The mock-requirements/v0 counterpart of render_and_check.py (which knows only legacy-requirements/v0).
Cross-checks clarifications.yaml and interactions.yaml. First written as mr_check.py in Locations run 01.

Usage: python check_mock_requirements.py <package folder> [--out-dir <folder>] [--check-only]
Writes 02-mock-requirements.md to --out-dir (default: the package folder) and prints the result; the G2 card
records it. Exit code 1 when a problem is found; WARN lines do not fail the run.
Needs PyYAML; falls back to %TEMP%\\pyyaml-rollover (prepare_page.py installs it there).
"""
import argparse
import os
import re
import sys
from collections import Counter
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.path.insert(0, str(Path(os.environ.get("TEMP", "")) / "pyyaml-rollover"))
    import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_and_check import EFFECTS, KINDS, OPERATIONS, esc  # noqa: E402

CONFIDENCE = {"observed", "inferred", "stated-not-drawn"}
FOUND_BY = {"static", "traversal", "mc"}
SEVERITY = {"HIGH", "MEDIUM", "LOW"}
REQUIRED = ("id", "key", "kind", "statement", "states", "evidence", "confidence")
LEGACY_ONLY = ("hidden", "quirk", "introduced_in", "naming", "layer", "boundary")
PLURAL_SHORTCUT = re.compile(r"\w\((?:s|es)\)")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


def check(pkg: Path, doc: dict, cls: dict, inter: dict, warnings: list[str]) -> list[str]:
    bad: list[str] = []
    mrs = doc.get("requirements") or []
    ids = {m.get("id") for m in mrs}
    states = {s["id"] for s in doc.get("state_vocabulary") or []}
    givens = {g["id"] for g in doc.get("given_vocabulary") or []}
    sources = {s["name"] for s in doc.get("sources") or []}
    aliases = doc.get("file_aliases") or {}
    unknowns = {u["id"]: u for u in doc.get("unknowns") or []}
    entries = {e["id"]: e for e in cls.get("entries") or []}
    prefix = (doc.get("page") or {}).get("key_prefix")

    if doc.get("schema") != "mock-requirements/v0":
        bad.append("header: schema is not mock-requirements/v0")
    if doc.get("written_blind_to_legacy") is not True:
        bad.append("header: written_blind_to_legacy is not true")
    for src in doc.get("sources") or []:
        if src.get("name") != "mc" and not src.get("sha256"):
            bad.append(f"header: source {src.get('name')} has no sha256")
    for dup, n in Counter(m.get("id") for m in mrs).items():
        if n > 1:
            bad.append(f"{dup}: duplicate id")

    seen = set()
    for m in mrs:
        mid = m.get("id", "(no id)")
        for f in REQUIRED:
            if f not in m:
                bad.append(f"{mid}: missing {f}")
        for f in LEGACY_ONLY:
            if f in m:
                bad.append(f"{mid}: legacy-only field {f}")
        kind = m.get("kind")
        if kind not in KINDS:
            bad.append(f"{mid}: bad kind {kind}")
        if kind == "causes" and m.get("effect") not in EFFECTS:
            bad.append(f"{mid}: causes without effect")
        parts = str(m.get("key", "")).split(".")
        if prefix and parts[0] != prefix:
            bad.append(f"{mid}: key prefix {parts[0]} is not {prefix}")
        if len(parts) not in (3, 4):
            bad.append(f"{mid}: key needs 3 or 4 segments")
        elif parts[2] not in OPERATIONS:
            bad.append(f"{mid}: operation {parts[2]} not in the closed list")
        if len(parts) >= 3 and parts[2] == "validate" and not m.get("applies_to"):
            bad.append(f"{mid}: validate without applies_to")
        if (m.get("key"), kind) in seen:
            bad.append(f"{mid}: (key, kind) not unique")
        seen.add((m.get("key"), kind))
        for s in m.get("states") or []:
            if s not in states:
                bad.append(f"{mid}: state {s} not in state_vocabulary")
        for g in m.get("given") or []:
            if g not in givens:
                bad.append(f"{mid}: given {g} not in given_vocabulary")
        texts = {str(lit.get("text", "")).strip() for lit in m.get("literals") or []}
        for q in re.findall(r'"([^"]+)"', str(m.get("statement", ""))):
            if q.strip() not in texts:
                bad.append(f"{mid}: quoted text not in literals: {q!r}")
            if PLURAL_SHORTCUT.search(q):
                bad.append(f"{mid}: quoted text {q!r} uses a plural shortcut; spell out each form")
        for lit in m.get("literals") or []:
            if lit.get("verbatim") is not True:
                bad.append(f"{mid}: literal not verbatim: {lit.get('text')!r}")
        for ev in m.get("evidence") or []:
            if ev.get("source") not in sources:
                bad.append(f"{mid}: evidence source {ev.get('source')} not in sources")
            if ev.get("source") != "mc" and ev.get("file") not in aliases:
                bad.append(f"{mid}: evidence file {ev.get('file')} not in file_aliases")
            if ev.get("found_by") not in FOUND_BY:
                bad.append(f"{mid}: found_by {ev.get('found_by')}")
            if not ev.get("lines") and ev.get("found_by") != "mc":
                bad.append(f"{mid}: evidence without lines")
        conf = m.get("confidence")
        if conf not in CONFIDENCE:
            bad.append(f"{mid}: confidence {conf}")
        if conf in ("inferred", "stated-not-drawn") and not m.get("notes"):
            bad.append(f"{mid}: {conf} without notes")
        if m.get("presentation") and kind != "shows":
            bad.append(f"{mid}: presentation on a non-shows MR")
        for u in [*(m.get("unknowns") or []), *(m.get("related_unknowns") or [])]:
            if u not in unknowns:
                bad.append(f"{mid}: unknown {u} not defined")
        if any(unknowns.get(u, {}).get("status", "open") == "open" for u in m.get("unknowns") or []) and conf == "observed":
            bad.append(f"{mid}: rests on an open unknown but is observed")
        open_cls = [c for c in m.get("clarifications") or [] if entries.get(c, {}).get("status", "open") == "open"]
        if open_cls and conf == "observed":
            warnings.append(f"WARN {mid}: cites open clarifications {open_cls} but is observed; "
                            "inferred if the statement rests on one")
        for c in m.get("clarifications") or []:
            if c not in entries:
                bad.append(f"{mid}: clarification {c} not in clarifications.yaml")
            elif mid not in (entries[c].get("affects") or []):
                bad.append(f"{mid}: cites {c}, which does not list it in affects (the fix may be the affects list)")

    for uid, u in unknowns.items():
        for ref in u.get("affects") or []:
            if ref not in ids:
                bad.append(f"{uid}: affects {ref}, which does not exist")

    sev: Counter = Counter()
    for cid, e in entries.items():
        if e.get("severity") not in SEVERITY:
            bad.append(f"{cid}: severity {e.get('severity')}")
        sev[e.get("severity")] += 1
        for f in ("location", "observed", "question", "recommendation", "status"):
            if not e.get(f):
                bad.append(f"{cid}: missing {f}")
        for ref in e.get("affects") or []:
            mr = next((x for x in mrs if x.get("id") == ref), None)
            if mr is None:
                bad.append(f"{cid}: affects {ref}, which does not exist")
            elif cid not in (mr.get("clarifications") or []):
                bad.append(f"{cid}: affects {ref}, which does not cite it")
        shot = (e.get("location") or {}).get("screenshot") if isinstance(e.get("location"), dict) else None
        if shot and not (pkg / shot).exists():
            bad.append(f"{cid}: screenshot {shot} missing")
    counts = cls.get("counts") or {}
    if counts:
        for k in SEVERITY:
            if counts.get(k) != sev[k]:
                bad.append(f"clarifications: counts.{k} {counts.get(k)} != {sev[k]}")

    for i in inter.get("interactions") or []:
        for c in i.get("clarifications") or []:
            if c not in entries:
                bad.append(f"{i.get('id')}: clarification {c} not in clarifications.yaml")
    for s in doc.get("state_vocabulary") or []:
        if s.get("render") and not (pkg / s["render"]).exists():
            bad.append(f"state {s['id']}: render {s['render']} missing")
    return bad


def render(doc: dict, cls: dict) -> str:
    mrs = doc.get("requirements") or []
    page = doc.get("page") or {}
    ds = doc.get("design_system") or {}
    superseded = f"; superseded by {ds['superseded_by']}" if ds.get("superseded_by") else ""
    out = [
        f"# Mock requirements: {page.get('name')} (DRAFT, {doc.get('status')})",
        "",
        "> Rendered by the skill's `scripts/check_mock_requirements.py` from `requirements.yaml`. Do not edit by hand.",
        "",
        f"**Written blind to legacy:** {'yes' if doc.get('written_blind_to_legacy') else 'no'}  ",
        f"**Route:** `{page.get('route')}` ({page.get('route_source')})  ",
        f"**Key prefix:** `{page.get('key_prefix')}` (page id: {page.get('id') or 'unset, from scope.md at G0'})  ",
        f"**Design system:** {ds.get('name')} {ds.get('version')}{superseded}",
        "",
        "## Sources",
        "",
        "| Name | File | sha256 |",
        "| --- | --- | --- |",
        *[f"| {s['name']} | `{s.get('file')}` | {s.get('sha256') or s.get('note', '')} |" for s in doc.get("sources") or []],
        "",
        "## Coverage",
        "",
    ]
    cov = doc.get("coverage") or {}
    for k in ("screen_states", "controls_with_handler", "logic_functions_reached", "text_promises"):
        c = cov.get(k) or {}
        out.append(f"- **{k.replace('_', ' ')}:** {c.get('mapped')}/{c.get('count')}. {esc(c.get('items'))}")
    out.append("- **Uncovered:** " + "; ".join(f"{u['item']} ({u['reason']})" for u in cov.get("uncovered") or []))
    out.append(f"- **Not drawn:** {cov.get('not_drawn')}")
    out += ["", "## State vocabulary", "", "| State | Condition | Render |", "| --- | --- | --- |"]
    out += [f"| `{s['id']}` | {esc(s['condition'])} | {s.get('render', '')} |" for s in doc.get("state_vocabulary") or []]
    out += ["", "## Requirements", "", "| Id | Kind | Key | Statement | Confidence | Clarifications |", "| --- | --- | --- | --- | --- | --- |"]
    for m in mrs:
        out.append(f"| {m['id']} | {m['kind']}{' (' + m['effect'] + ')' if m.get('effect') else ''} | `{m['key']}` | "
                   f"{esc(m['statement'])} | {m['confidence']} | {', '.join(m.get('clarifications') or [])} |")
    out += ["", "## Notes per requirement", ""]
    out += [f"- **{m['id']}:** {esc(m['notes'])}" for m in mrs if m.get("notes")]
    out += ["", "## Unknowns (not routed to the user)", "", "| Id | Question | Affects | Route to | Status |", "| --- | --- | --- | --- | --- |"]
    out += [f"| {u['id']} | {esc(u['question'])} | {', '.join(u.get('affects') or [])} | {u.get('route_to', '')} | {u.get('status')} |"
            for u in doc.get("unknowns") or []]
    out += ["", "## Clarification log (G2)", "", "| Id | Severity | Question | Recommendation | Status |", "| --- | --- | --- | --- | --- |"]
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    for e in sorted(cls.get("entries") or [], key=lambda e: order.get(e.get("severity"), 3)):
        out.append(f"| {e['id']} | {e['severity']} | {esc(e['question'])} | {esc(e['recommendation'])} | {e['status']} |")
    by_kind = dict(sorted(Counter(m["kind"] for m in mrs).items()))
    by_conf = dict(sorted(Counter(m["confidence"] for m in mrs).items()))
    out += ["", "## Counts", "", f"- MRs: {len(mrs)}; by kind: {by_kind}; by confidence: {by_conf}", ""]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--check-only", action="store_true", help="do not write 02-mock-requirements.md")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    pkg = args.package
    doc = load(pkg / "requirements.yaml")
    cls = load(pkg / "clarifications.yaml")
    inter = load(pkg / "interactions.yaml")
    warnings: list[str] = []
    problems = check(pkg, doc, cls, inter, warnings)
    if not args.check_only:
        out_dir = args.out_dir or pkg
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "02-mock-requirements.md").write_text(render(doc, cls), encoding="utf-8")
    mrs = doc.get("requirements") or []
    print("\n".join([
        "requirements.yaml, clarifications.yaml, interactions.yaml: parsed with PyYAML safe_load",
        f"MRs: {len(mrs)}; by kind: {dict(sorted(Counter(m.get('kind') for m in mrs).items()))}",
        f"clarifications: {len(cls.get('entries') or [])}; interactions: {len(inter.get('interactions') or [])}",
        f"problems: {len(problems)}; warnings: {len(warnings)}",
        *[f"  - {p}" for p in problems],
        *[f"  - {w}" for w in warnings],
    ]))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
