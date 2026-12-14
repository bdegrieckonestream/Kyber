"""Self-check the consolidated register and render 0003-consolidated-requirements.md from it.

Stage 4's counterpart of render_and_check.py, for consolidated-requirements/v0
(references/stages/stage-4-reconciliation.md). Reads the packet's brainstorming/requirements.yaml, the two
source files it imports, contracts/needs.yaml, run/decisions.md, and rollover-state.yaml (asks_open).

Usage: python check_register.py <packet folder> [--stage N] [--out-dir <folder>] [--check-only]
Writes 0003-consolidated-requirements.md to --out-dir (default: <packet>/brainstorming) and prints the result.
Exit code 1 when a problem is found; WARN lines do not fail the run.

--stage 4 or 5: statuses past Baselined fail (the register is written before Stage 6 sets them).
--stage 6: Implemented and Suspect are allowed as well.
--stage 7 or later: G7's blocks become problems (an R-* below Verified without a waiver, any Suspect,
  a loss accepted only by delegation, an open ask).
Without --stage, every status is allowed and G7's blocks are warnings.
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
from render_and_check import KINDS, OPERATIONS, esc  # noqa: E402

ORIGINS = {"legacy", "mock", "both", "platform", "derived"}
MATCH = {"match", "restyled", "reworked", "relocated", "mock-gap", "mock-removes", "contradiction", "ambiguous",
         "new-in-mock", "new-in-mock-no-backend", "promised-not-drawn", "legacy-quirk", "derived", "platform",
         "uncovered"}
PARITY = {"Preserve", "Transform", "Drop", "Add", "Defer", "Moved"}
METHODS = {"test", "demonstration", "inspection", "analysis"}
PLACEMENT = {"react", "synapse-server", "xperiflow", "dataflow"}
STATUS_ORDER = ["Draft", "Baselined", "Implemented", "Verified", "Accepted"]
SIDE_STATUS = {"Suspect", "Waived", "Superseded"}
REQUIRED = ("id", "title", "view", "key", "kind", "statement", "origin", "derived_from", "match_status", "parity",
            "acceptance", "verification_method", "placement", "needs", "status")
PLURAL_SHORTCUT = re.compile(r"\w\((?:s|es)\)")
SOURCE_ID = re.compile(r"\b(?:LR|MR)-[A-Z0-9]+-\d+\b")
DECISION_ROW = re.compile(r"^\|\s*([A-Z]{1,3}-\d+)\s*\|", re.M)
DECISION_TOKEN = re.compile(r"(?<![\w-])(?:R-[A-Z0-9]+-\d+|[A-Z]{1,3}-\d+)\b")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


class Report:
    def __init__(self) -> None:
        self.problems: list[str] = []
        self.warnings: list[str] = []

    def fail(self, where: str, msg: str) -> None:
        self.problems.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"WARN {where}: {msg}")


def allowed_statuses(stage: int | None) -> set[str]:
    if stage is None or stage >= 7:
        return set(STATUS_ORDER) | SIDE_STATUS
    if stage <= 5:
        return {"Draft", "Baselined", "Waived", "Superseded"}
    return {"Draft", "Baselined", "Implemented", "Waived", "Superseded", "Suspect"}


def source_ids(doc: dict, prefix: str) -> set[str]:
    return {r.get("id") for r in doc.get("requirements") or [] if str(r.get("id", "")).startswith(prefix)}


def text_of(obj: object) -> str:
    return yaml.safe_dump(obj, allow_unicode=True, width=10_000) if obj else ""


def check(packet: Path, reg: dict, legacy: dict, mock: dict, needs: dict, decisions_md: str, state: dict,
          stage: int | None, rep: Report) -> None:
    rs = reg.get("requirements") or []
    ids = [r.get("id") for r in rs]
    id_set = set(ids)
    lr_ids = source_ids(legacy, "LR-")
    mr_ids = source_ids(mock, "MR-")
    other_ids = {x.get("id") for d in (legacy, mock) for k in ("constraints", "unknowns") for x in d.get(k) or []}
    need_ids = {n.get("id") for n in needs.get("needs") or []}
    decision_ids = set(DECISION_ROW.findall(decisions_md))
    decision_ids |= {d.get("id") for d in reg.get("decisions") or [] if isinstance(d, dict)}
    prefix = (legacy.get("page") or {}).get("key_prefix") or (mock.get("page") or {}).get("key_prefix")
    statuses = allowed_statuses(stage)
    final = stage is not None and stage >= 7

    if reg.get("schema") != "consolidated-requirements/v0":
        rep.fail("header", "schema is not consolidated-requirements/v0")
    for name in ("legacy", "mock"):
        src = (reg.get("sources") or {}).get(name) or {}
        if name == "mock" and src.get("no_mock"):
            continue
        if not src.get("path") or not (packet / src["path"]).exists():
            rep.fail("sources", f"{name} path {src.get('path')} does not exist in the packet")
        if not src.get("commit"):
            rep.warn("sources", f"{name} has no commit")
    for dup, count in Counter(ids).items():
        if count > 1:
            rep.fail(str(dup), "duplicate id")

    seen: set[tuple[str, str]] = set()
    cited = ""
    for r in rs:
        rid = r.get("id", "(no id)")
        status = r.get("status")
        for field in REQUIRED:
            if field not in r:
                rep.fail(rid, f"missing {field}")
        if not re.fullmatch(r"R-[A-Z0-9]+-\d+", str(rid)):
            rep.fail(rid, "id is not R-{VIEW}-{n}")
        if r.get("kind") not in KINDS:
            rep.fail(rid, f"bad kind {r.get('kind')}")
        for field, values in (("origin", ORIGINS), ("match_status", MATCH), ("parity", PARITY),
                              ("verification_method", METHODS), ("placement", PLACEMENT)):
            if r.get(field) not in values:
                rep.fail(rid, f"{field} {r.get(field)} not in {sorted(values)}")
        if status not in STATUS_ORDER and status not in SIDE_STATUS:
            rep.fail(rid, f"status {status} is not a register status")
        elif status not in statuses:
            rep.fail(rid, f"status {status} is not allowed at Stage {stage}")
        if status == "Superseded":
            target = r.get("superseded_by")
            if target not in id_set:
                rep.fail(rid, f"Superseded without a superseded_by that exists ({target})")
        elif not r.get("acceptance"):
            rep.fail(rid, "no acceptance criteria")
        for item in r.get("acceptance") or []:
            if not isinstance(item, dict) or not all(item.get(k) for k in ("given", "when", "then")):
                rep.fail(rid, f"acceptance item without given, when, and then: {item}")
        if status == "Waived" and not r.get("decisions"):
            rep.fail(rid, "Waived without a decision")

        parts = str(r.get("key", "")).split(".")
        if prefix and parts[0] != prefix:
            rep.fail(rid, f"key prefix {parts[0]} is not {prefix}")
        if len(parts) < 3 or parts[2] not in OPERATIONS:
            rep.warn(rid, f"key {r.get('key')} has no operation from the closed list in its third segment")
        if status != "Superseded":
            pair = (r.get("key"), r.get("kind"))
            if pair in seen:
                rep.fail(rid, f"(key, kind) not unique: {pair}")
            seen.add(pair)

        derived = r.get("derived_from") or []
        if not derived and r.get("origin") not in ("platform",):
            rep.fail(rid, f"origin {r.get('origin')} with no derived_from")
        has_lr = any(str(d).startswith("LR-") for d in derived)
        has_mr = any(str(d).startswith("MR-") for d in derived)
        expected = {"both": has_lr and has_mr, "legacy": has_lr and not has_mr, "mock": has_mr and not has_lr}
        if r.get("origin") in expected and not expected[r["origin"]]:
            rep.warn(rid, f"origin {r['origin']} but derived_from is {derived}; say in notes what the other side is")
        for ref in derived:
            if str(ref).startswith("LR-") and ref not in lr_ids:
                rep.fail(rid, f"derived_from {ref} is not in the legacy requirements")
            elif str(ref).startswith("MR-") and ref not in mr_ids:
                rep.fail(rid, f"derived_from {ref} is not in the mock requirements")
            elif not str(ref).startswith(("LR-", "MR-")) and ref not in other_ids:
                rep.warn(rid, f"derived_from {ref} is not a constraint or unknown of either source")
        for ref in r.get("needs") or []:
            if need_ids and ref not in need_ids:
                rep.fail(rid, f"need {ref} is not in contracts/needs.yaml")
        for ref in r.get("decisions") or []:
            if decision_ids and ref not in decision_ids:
                rep.fail(rid, f"decision {ref} is not in run/decisions.md or the register's decisions")

        for quoted in re.findall(r'"([^"]+)"', str(r.get("statement", ""))):
            if PLURAL_SHORTCUT.search(quoted):
                rep.fail(rid, f"quoted text {quoted!r} uses a plural shortcut; spell out each form")
        cited += " ".join(str(d) for d in derived) + " "

        if final and status not in ("Verified", "Accepted", "Waived", "Superseded"):
            rep.fail(rid, f"status {status} is below Verified without a waiver (blocks G7)")
        if status == "Suspect":
            (rep.fail if final else rep.warn)(rid, "Suspect (blocks G7)")

    loss = reg.get("loss_register") or {}
    for section, items in loss.items():
        for item in items or []:
            if isinstance(item, dict):
                if section != "gained" and not item.get("decision"):
                    rep.fail(f"loss_register.{section}", f"item without a decision: {str(item.get('item'))[:60]}")
                for token in DECISION_TOKEN.findall(str(item.get("decision", ""))):
                    if decision_ids and token not in decision_ids and token not in id_set:
                        rep.warn(f"loss_register.{section}", f"decision {token} is not in run/decisions.md")
    cited += text_of(loss)
    cited_ids = set(SOURCE_ID.findall(cited))
    for ref in sorted((lr_ids | mr_ids) - cited_ids, key=lambda x: (x[:2], int(x.rsplit("-", 1)[1]))):
        rep.fail(ref, "not cited by any R-* derived_from or Loss Register item")

    sign = reg.get("sign_offs") or {}
    entries = [("baseline", sign.get("baseline")), ("completion", sign.get("completion"))]
    entries += [("loss_acceptance", x) for x in sign.get("loss_acceptance") or []]
    for name, entry in entries:
        if isinstance(entry, dict) and str(entry.get("status", "")).startswith("approved") and not entry.get("quote"):
            rep.fail(f"sign_offs.{name}", "approved without the user's quote")
    for entry in sign.get("loss_acceptance") or []:
        if isinstance(entry, dict) and "delegat" in str(entry.get("status", "")):
            (rep.fail if final else rep.warn)("sign_offs.loss_acceptance", "a loss accepted only by delegation (blocks G7)")
    asks = state.get("asks_open") or []
    if asks:
        (rep.fail if final else rep.warn)("asks_open", f"open asks {asks} (block G4 for the R-* they pause, and G7)")


def render(reg: dict, state: dict, problems: int) -> str:
    rs = reg.get("requirements") or []
    page = (state.get("rollover") or {})
    sign = reg.get("sign_offs") or {}
    asks = state.get("asks_open") or []
    loss = reg.get("loss_register") or {}
    out = [f"# Consolidated requirements: {page.get('name') or ''} ({page.get('page_id') or ''})".rstrip(), ""]
    if asks:
        out += [f"> **Asks open: {', '.join(asks)}.** The requirements they pause stay Draft.", ""]
    out += ["> Rendered by the skill's `scripts/check_register.py` from `requirements.yaml`. Do not edit by hand.", ""]
    srcs = reg.get("sources") or {}
    out.append("**Sources:** " + "; ".join(f"{k} `{v.get('path')}`" + (f" @ `{v['commit']}`" if v.get("commit") else "")
                                        for k, v in srcs.items() if isinstance(v, dict)))
    out.append(f"**Validator:** {problems} problems")
    out += ["", "## Sign-off", "", "| Sign-off | Status | At | Words |", "| --- | --- | --- | --- |"]
    for name, entry in [("Baseline", sign.get("baseline")), ("Completion", sign.get("completion"))] + \
                       [("Loss acceptance", x) for x in sign.get("loss_acceptance") or []]:
        entry = entry or {}
        out.append(f"| {name} | {esc(entry.get('status', 'not given'))} | {esc(entry.get('at', ''))} | {esc(entry.get('quote', ''))} |")
    if reg.get("roles_missing"):
        out += ["", f"Missing roles: {', '.join(reg['roles_missing'])}."]

    counts = {f: Counter(r.get(f) for r in rs) for f in ("status", "origin", "parity", "match_status", "view")}
    out += ["", "## Summary", "", f"{len(rs)} requirements."]
    for field, title in (("status", "Status"), ("origin", "Origin"), ("parity", "Parity"), ("match_status", "Match status")):
        out.append(f"- **{title}:** " + ", ".join(f"{k} {v}" for k, v in sorted(counts[field].items(), key=lambda kv: -kv[1])))

    out += ["", "## Loss Register", ""]
    for section, items in loss.items():
        out += [f"### {section.replace('_', ' ').capitalize()} ({len(items or [])})", ""]
        for item in items or []:
            if isinstance(item, dict):
                note = f" Release note: {item['release_note']}" if item.get("release_note") else ""
                out.append(f"- {esc(item.get('item'))} ({esc(item.get('decision'))}).{note}")
            else:
                out.append(f"- {esc(item)}")
        out.append("")

    out += ["## Decisions needed", ""]
    out += [f"- {a}" for a in asks] or ["None open."]

    out += ["", "## Requirements by view", ""]
    for view in counts["view"]:
        out += [f"### {view}", "", "| ID | Title | Kind | Parity | Status | Requirement (EARS) | Derived from | Decisions |",
                "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in (x for x in rs if x.get("view") == view):
            out.append(f"| {r.get('id')} | {esc(r.get('title'))} | {r.get('kind')} | {r.get('parity')} | {r.get('status')} | "
                       f"{esc(r.get('statement'))} | {', '.join(map(str, r.get('derived_from') or [])) or '-'} | "
                       f"{', '.join(r.get('decisions') or []) or '-'} |")
        out.append("")

    out += ["## Acceptance criteria", ""]
    for r in rs:
        if not r.get("acceptance"):
            continue
        out += [f"**{r['id']} {esc(r.get('title'))}** ({r.get('verification_method')})", ""]
        out += [f"- Given {esc(a.get('given'))}, when {esc(a.get('when'))}, then {esc(a.get('then'))}."
                for a in r["acceptance"] if isinstance(a, dict)]
        out.append("")

    ref = (reg.get("decisions") or {}).get("ref") if isinstance(reg.get("decisions"), dict) else None
    out += ["## Decision log", "", f"In `{ref}`." if ref else f"{len(reg.get('decisions') or [])} entries in the register.", ""]
    history = [r for r in rs if r.get("history") or r.get("notes")]
    out += ["## Change log", ""]
    out += [f"- **{r['id']}:** {esc(r.get('history') or '')} {esc(r.get('notes') or '')}".rstrip() for r in history] or ["None."]
    out.append("")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--stage", type=int)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--check-only", action="store_true", help="do not write 0003-consolidated-requirements.md")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    packet = args.packet
    reg = load(packet / "brainstorming" / "requirements.yaml")
    srcs = reg.get("sources") or {}
    legacy = load(packet / (srcs.get("legacy") or {}).get("path", "evidence/legacy/requirements.yaml"))
    mock = load(packet / (srcs.get("mock") or {}).get("path", "evidence/mock/requirements.yaml"))
    needs = load(packet / "contracts" / "needs.yaml")
    decisions_path = packet / "run" / "decisions.md"
    decisions_md = decisions_path.read_text(encoding="utf-8") if decisions_path.exists() else ""
    state = load(packet / "rollover-state.yaml")
    rep = Report()
    check(packet, reg, legacy, mock, needs, decisions_md, state, args.stage, rep)
    if not args.check_only:
        out_dir = args.out_dir or packet / "brainstorming"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "0003-consolidated-requirements.md").write_text(render(reg, state, len(rep.problems)), encoding="utf-8")
    rs = reg.get("requirements") or []
    print("\n".join([
        "brainstorming/requirements.yaml and its sources: parsed with PyYAML safe_load",
        f"stage: {args.stage if args.stage is not None else 'any'}; R-*: {len(rs)}; by status: "
        f"{dict(sorted(Counter(r.get('status') for r in rs).items()))}",
        f"legacy LRs: {len(source_ids(legacy, 'LR-'))}; mock MRs: {len(source_ids(mock, 'MR-'))}; "
        f"needs: {len((needs.get('needs') or []))}",
        f"problems: {len(rep.problems)}; warnings: {len(rep.warnings)}",
        *[f"  - {p}" for p in rep.problems],
        *[f"  - {w}" for w in rep.warnings],
    ]))
    sys.exit(1 if rep.problems else 0)


if __name__ == "__main__":
    main()
