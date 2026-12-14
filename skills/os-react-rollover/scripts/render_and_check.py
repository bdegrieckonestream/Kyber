"""Self-check a Stage 1 package and render 01-legacy-requirements.md from requirements.yaml.

Runs the mechanical items of the self-check in references/requirements-v0-format.md. The judgment
items (no structural LR states a purpose, hidden pairs make sense) stay manual.

Usage: python render_and_check.py <package folder> [--out-dir <folder>] [--check-only] [--partial]
       [--no-citations] [--repo-root <source name>=<path>]
Writes 01-legacy-requirements.md and self-check.txt to --out-dir (default: the package folder).
Exit code 1 when a problem is found; WARN lines do not fail the run.

--partial: for a file still being written. LRs with `draft: true` are skipped (only duplicate ids are checked),
  whole-document checks become warnings, and the remaining drafts are counted. Run it after each batch of LRs.
Without --partial (the final check): any `draft: true` or placeholder text (TODO(draft), TODO(agent), TBD) in
  requirements.yaml, surface-refs.yaml, nav-map-entry.yaml, 00-page.md, or 02-optimal-context.md fails.
Citations: every evidence `path` + `lines` that resolves to a file (sources[].path, path_base, path_aliases, or
  --repo-root) must exist and have those lines (fail); a Lens `fact` whose symbols are not within 10 lines of the
  citation warns. That warning is a hint: the symbol may be a caller, a constant defined elsewhere, or an argument.
Unknowns are checked both ways: an open unknown's `affects` and the LRs that cite it must agree.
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

PLACEHOLDER = re.compile(r"TODO\((?:draft|agent)\)|\bTBD\b|<placeholder>")
FACT_NOISE = {"binding", "selection_changed", "param_write", "slot_write", "xperiflow_call", "user_message", "table_shape",
              "navigation_override", "dialog_launch", "onestream_db", "job_post", "ui_build", "xfbr_return", "page_definition",
              "data_set", "when", "else", "then", "always", "via", "throw", "XFUserMsgException", "ShowMessage", "WSMU"}

OPERATIONS = {"list", "view", "select", "filter", "search", "sort", "page", "create", "edit", "delete", "archive",
              "toggle", "run", "export", "navigate", "validate", "lock", "empty", "error", "load", "copy",
              "refresh", "open", "cancel", "confirm"}
KINDS = {"shows", "offers", "enforces", "causes", "handles"}
EFFECTS = {"backend", "session", "navigation"}
FOUND_BY = {"lens", "manual", "runtime", "screenshot"}
SURFACES = {"dashboard", "embedded-web", "platform-chrome"}
DERIVED = {"lens-fact", "manual-read", "constraint", "unknown"}
QUIRK_TARGETS = {"rule", "outcome", "literal", "edge"}
ENTRY_KINDS = {"offered", "swapped_in"}
GUARD_OUTCOMES = {"blocked", "redirected", "variant", "none"}
REQUIRED = ("id", "key", "kind", "statement", "states", "derived_from", "evidence", "naming", "confidence",
            "hidden", "quirk", "surface")
REPO_SOURCES = {"solution", "frameworks", "xbr"}
SYMBOL_WINDOW = 10


def esc(text: object) -> str:
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


class Report:
    def __init__(self, partial: bool = False) -> None:
        self.problems: list[str] = []
        self.warnings: list[str] = []
        self.partial = partial

    def fail(self, where: str, msg: str) -> None:
        self.problems.append(f"{where}: {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"WARN {where}: {msg}")

    def whole(self, where: str, msg: str) -> None:
        """A whole-document rule: a warning while the file is partial, a problem in the final check."""
        (self.warn if self.partial else self.fail)(where, msg)


def boundary_owner(lr: dict) -> str | None:
    boundary = lr.get("boundary") or {}
    return boundary.get("owned_by")


def check(doc: dict, refs: dict, rep: Report) -> None:
    lrs = doc.get("requirements") or []
    ids = [lr.get("id") for lr in lrs]
    id_set = set(ids)
    states = {s["id"] for s in doc.get("state_vocabulary") or []}
    givens = {g["id"] for g in doc.get("given_vocabulary") or []}
    sources = {s["name"] for s in doc.get("sources") or []}
    unknowns = {u["id"]: u for u in doc.get("unknowns") or []}
    prefix = (doc.get("page") or {}).get("key_prefix")

    for dup, count in Counter(ids).items():
        if count > 1:
            rep.fail(str(dup), "duplicate id")

    for u in unknowns.values():
        if u.get("draft") and rep.partial:
            continue
        status = u.get("status", "open")
        if status not in ("open", "resolved"):
            rep.fail(u["id"], f"status {status} is not open or resolved")
        if status == "resolved" and not u.get("resolution"):
            rep.fail(u["id"], "resolved without resolution")
        for ref in u.get("affects") or []:
            if ref not in id_set:
                rep.fail(u["id"], f"affects {ref}, which does not exist")

    seen_key_kind: set[tuple[str, str]] = set()
    for lr in lrs:
        lid = lr.get("id", "(no id)")
        if lr.get("draft") and rep.partial:
            continue
        for field in REQUIRED:
            if field not in lr:
                rep.fail(lid, f"missing {field}")
        kind = lr.get("kind")
        if kind not in KINDS:
            rep.fail(lid, f"bad kind {kind}")
        if kind == "causes" and lr.get("effect") not in EFFECTS:
            rep.fail(lid, "causes without effect backend, session, or navigation")
        parts = str(lr.get("key", "")).split(".")
        if prefix and parts[0] != prefix:
            rep.fail(lid, f"key prefix {parts[0]} is not {prefix}")
        if len(parts) not in (3, 4):
            rep.fail(lid, f"key needs 3 or 4 segments (one facet at most): {lr.get('key')}")
        if len(parts) >= 3 and parts[2] not in OPERATIONS:
            rep.fail(lid, f"operation {parts[2]} not in the closed list")
        pair = (lr.get("key"), kind)
        if pair in seen_key_kind:
            rep.fail(lid, f"(key, kind) not unique: {pair}")
        seen_key_kind.add(pair)

        for state in lr.get("states") or []:
            if state not in states:
                rep.fail(lid, f"state {state} not in state_vocabulary")
        for given in lr.get("given") or []:
            if not givens:
                rep.warn(lid, f"given {given} but no given_vocabulary is declared")
            elif given not in givens:
                rep.fail(lid, f"given {given} not in given_vocabulary")

        derived = lr.get("derived_from") or []
        if not derived:
            rep.fail(lid, "derived_from is empty")
        for item in derived:
            if item.get("type") not in DERIVED:
                rep.fail(lid, f"derived_from type {item.get('type')}")
            if not item.get("ref"):
                rep.fail(lid, "derived_from item without ref")
        for ev in lr.get("evidence") or []:
            if ev.get("source") not in sources:
                rep.fail(lid, f"evidence source {ev.get('source')} not in sources")
            if ev.get("found_by") not in FOUND_BY:
                rep.fail(lid, f"found_by {ev.get('found_by')}")
            if ev.get("found_by") == "lens" and not ev.get("fact"):
                rep.fail(lid, "lens evidence without fact")
            if not ev.get("path"):
                rep.fail(lid, "evidence without path")
            if not ev.get("layer"):
                rep.fail(lid, "evidence without layer")

        literals = lr.get("literals") or []
        texts = {str(lit.get("text", "")).strip() for lit in literals}
        for quoted in re.findall(r'"([^"]+)"', str(lr.get("statement", ""))):
            if quoted.strip() not in texts:
                rep.fail(lid, f"quoted UI text not in literals: {quoted!r}")
        for lit in literals:
            if lit.get("verbatim") is not True:
                rep.fail(lid, f"literal not verbatim: {lit.get('text')!r}")

        resting = lr.get("unknowns") or []
        related = lr.get("related_unknowns") or []
        for ref in [*resting, *related]:
            if ref not in unknowns:
                rep.fail(lid, f"unknown {ref} not defined")
        for ref in [*resting, *related]:
            u = unknowns.get(ref)
            if u and u.get("status", "open") == "open" and lid not in (u.get("affects") or []):
                rep.whole(lid, f"cites {ref}, whose affects omits {lid} (the fix may be the affects list)")
        open_resting = [u for u in resting if unknowns.get(u, {}).get("status", "open") == "open"]
        if open_resting and lr.get("confidence") != "inferred":
            rep.fail(lid, f"rests on open unknowns {open_resting} but is not inferred")
        if lr.get("confidence") not in ("observed", "inferred"):
            rep.fail(lid, f"confidence {lr.get('confidence')}")
        if lr.get("confidence") == "inferred" and not lr.get("notes"):
            rep.fail(lid, "inferred without notes")
        if lr.get("naming") not in ("semantic", "structural"):
            rep.fail(lid, f"naming {lr.get('naming')}")
        quirk = lr.get("quirk")
        if quirk not in (False, None) and (not isinstance(quirk, dict) or quirk.get("target") not in QUIRK_TARGETS):
            rep.fail(lid, "quirk must be false or {target, reason}")
        if kind == "causes" and lr.get("hidden") and not re.search(r"(?i)visible pair|pair|no visible", lr.get("notes") or ""):
            rep.fail(lid, "hidden causes without a visible pair or a note")
        if len(parts) >= 3 and parts[2] == "validate" and not lr.get("applies_to"):
            rep.fail(lid, "validate key without applies_to")
        if lr.get("presentation") and kind != "shows":
            rep.fail(lid, "presentation on a non-shows LR")
        if lr.get("surface") not in SURFACES:
            rep.fail(lid, f"surface {lr.get('surface')}")

    for u in unknowns.values():
        if u.get("status", "open") != "open":
            continue
        for ref in u.get("affects") or []:
            lr = next((x for x in lrs if x.get("id") == ref), None)
            if lr and u["id"] not in (lr.get("unknowns") or []) and u["id"] not in (lr.get("related_unknowns") or []):
                rep.whole(u["id"], f"affects {ref}, which lists it in neither unknowns nor related_unknowns "
                                   "(the fix may be the affects list)")

    for bo in (doc.get("coverage") or {}).get("backend_operations") or []:
        if not bo.get("used_by") and not bo.get("no_visible_effect"):
            rep.whole(bo["id"], "no used_by and no no_visible_effect")
        for ref in bo.get("used_by") or []:
            if ref not in id_set:
                rep.whole(bo["id"], f"used_by {ref}, which does not exist")

    if doc.get("written_blind_to_mock") is not True:
        rep.fail("V12", "written_blind_to_mock is not true")
    for src in doc.get("sources") or []:
        if src.get("name") in REPO_SOURCES and not src.get("commit"):
            rep.fail("V12", f"source {src.get('name')} has no commit")

    check_surfaces([lr for lr in lrs if not (rep.partial and lr.get("draft"))], refs, rep)


def find_drafts(obj, path: str = "") -> list[str]:
    """Paths of every `draft: true` and every placeholder string inside a parsed YAML document."""
    found = []
    if isinstance(obj, dict):
        label = obj.get("id") or obj.get("surface") or obj.get("name") or obj.get("package")
        here = f"{path}/{label}" if label else path
        if obj.get("draft") is True:
            found.append(f"{here}: draft: true")
        for key, value in obj.items():
            found += find_drafts(value, f"{here}.{key}" if not label else f"{here}.{key}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            found += find_drafts(item, f"{path}[{i}]")
    elif isinstance(obj, str) and PLACEHOLDER.search(obj):
        found.append(f"{path}: placeholder {PLACEHOLDER.search(obj).group(0)}")
    return found


def check_final(package: Path, docs: dict, rep: Report) -> int:
    count = 0
    for name, doc in docs.items():
        for item in find_drafts(doc):
            count += 1
            rep.fail(name, item.lstrip("/."))
    for name in ("00-page.md", "02-optimal-context.md"):
        path = package / name
        if path.exists():
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if PLACEHOLDER.search(line):
                    count += 1
                    rep.fail(name, f"line {n}: placeholder left: {line.strip()[:100]}")
    return count


def resolve_roots(doc: dict, package: Path, overrides: dict[str, str]) -> dict[str, Path]:
    roots: dict[str, Path] = {}
    for src in doc.get("sources") or []:
        base = overrides.get(src.get("name")) or src.get("path_base") or src.get("path")
        if not base:
            continue
        candidate = Path(str(base))
        if not candidate.is_absolute():
            candidate = (package / candidate)
        if candidate.is_dir():
            roots[src["name"]] = candidate
    if "lens" not in roots:
        for name in ("solution",):
            if name in roots:
                roots["lens"] = roots[name]
    return roots


def line_numbers(lines: object) -> list[int] | None:
    text = str(lines if lines is not None else "").strip()
    if not text or not re.fullmatch(r"[\d,\s\-]+", text):
        return None
    out: list[int] = []
    for part in re.split(r"\s*,\s*", text):
        if "-" in part:
            a, b = part.split("-", 1)
            if a.strip().isdigit() and b.strip().isdigit():
                out += [int(a), int(b)]
        elif part.strip().isdigit():
            out.append(int(part))
    return out or None


def open_lines(path: Path) -> list[str] | None:
    text_path = "\\\\?\\" + str(path.resolve()) if os.name == "nt" else str(path)
    try:
        raw = Path(text_path).read_bytes()
    except OSError:
        return None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16").splitlines()
    return raw.decode("utf-8-sig", errors="replace").splitlines()


def check_citations(doc: dict, package: Path, overrides: dict[str, str], rep: Report) -> tuple[int, int]:
    roots = resolve_roots(doc, package, overrides)
    aliases = doc.get("path_aliases") or {}
    checked = skipped = 0
    cache: dict[Path, list[str] | None] = {}
    for lr in doc.get("requirements") or []:
        if rep.partial and lr.get("draft"):
            continue
        lid = lr.get("id", "(no id)")
        for ev in lr.get("evidence") or []:
            nums = line_numbers(ev.get("lines"))
            path = str(ev.get("path") or "")
            root = roots.get(ev.get("source"))
            if nums is None or not path or (root is None and ev.get("source") != "lens"):
                skipped += 1
                continue
            head, _, rest = path.partition("/")
            if head in aliases:
                path = f"{aliases[head]}/{rest}"
            candidates = [root / path] if root is not None else []
            if ev.get("source") == "lens":
                candidates += [r / path for r in roots.values()] + [package / path]
                candidates += [run / path for run in sorted((package / "lens-runs").glob("run-*"))]
            if not candidates:
                skipped += 1
                continue
            target = None
            for candidate in candidates:
                if candidate not in cache:
                    cache[candidate] = open_lines(candidate)
                if cache[candidate] is not None:
                    target = candidate
                    break
            if target is None:
                (rep.fail if ev.get("source") in REPO_SOURCES else rep.warn)(lid, f"cited file not found: {ev.get('source')} {ev.get('path')}")
                checked += 1
                continue
            body = cache[target] or []
            checked += 1
            beyond = [n for n in nums if n > len(body) or n < 1]
            if beyond:
                rep.fail(lid, f"cited lines {beyond} beyond the end of {ev.get('path')} ({len(body)} lines)")
                continue
            if ev.get("found_by") == "lens" and ev.get("fact"):
                symbols = {s for s in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", str(ev["fact"]))
                           if s not in FACT_NOISE and (re.search(r"[A-Z_]", s[1:]) or "_" in s)}
                window = "\n".join(body[max(0, min(nums) - 1 - SYMBOL_WINDOW): max(nums) + SYMBOL_WINDOW])
                if symbols and not any(s in window for s in symbols):
                    rep.warn(lid, f"none of {sorted(symbols)[:4]} near {ev.get('path')}:{ev.get('lines')}")
    return checked, skipped


def check_surfaces(lrs: list[dict], refs: dict, rep: Report) -> None:
    if not refs:
        rep.warn("surface-refs.yaml", "missing; no shared surface or frame checks ran")
        return
    if refs.get("chrome_surfaces"):
        rep.whole("surface-refs.yaml", "chrome_surfaces is replaced by one frame reference")
    for ref in refs.get("surface_refs") or []:
        name = ref.get("surface")
        entry = ref.get("entry", "offered")
        if entry not in ENTRY_KINDS:
            rep.fail(name, f"entry {entry} is not offered or swapped_in")
        owners = [lr for lr in lrs if boundary_owner(lr) == name]
        offers = [lr for lr in owners if lr.get("kind") == "offers"]
        if entry == "offered" and len(offers) != 1:
            rep.whole(name, f"offered surface needs exactly one offers LR with its boundary, found {len(offers)}")
        if entry == "swapped_in" and (offers or not owners):
            rep.whole(name, "swapped-in surface needs a non-offers LR with its boundary and no offers LR")
        host_lr = ref.get("host_lr")
        if host_lr and host_lr not in {lr.get("id") for lr in owners}:
            rep.whole(name, f"host_lr {host_lr} has no boundary owned by this surface")
        for guard in ref.get("guards") or []:
            if not guard.get("condition") or guard.get("outcome") not in GUARD_OUTCOMES:
                rep.fail(name, "guard needs a condition and an outcome of blocked, redirected, variant, or none")
        if (ref.get("available_when") or {}).get("message_on_fail") and not ref.get("guards"):
            rep.warn(name, "available_when.message_on_fail is replaced by guards")
    frame = refs.get("frame")
    if frame:
        package = frame.get("package")
        frame_lrs = [lr for lr in lrs if boundary_owner(lr) == package]
        if len(frame_lrs) != 1 or frame_lrs[0].get("kind") != "shows" or (frame_lrs[0].get("boundary") or {}).get("scope") != "frame":
            rep.whole(f"frame {package}", "needs exactly one shows LR with boundary {owned_by: <frame package>, scope: frame}")


def opener_text(ref: dict) -> str:
    opened = ref.get("opened_by") or {}
    component = opened.get("component") or {}
    task = opened.get("task") or {}
    return opened.get("summary") or component.get("tooltip") or component.get("label") or task.get("raw") or ""


def render(doc: dict, refs: dict) -> str:
    lrs = doc.get("requirements") or []
    cov = doc.get("coverage") or {}
    page = doc.get("page") or {}
    unknowns = doc.get("unknowns") or []
    kinds = Counter(lr.get("kind") for lr in lrs)
    adapters = (doc.get("layers") or {}).get("adapters") or []
    src = "; ".join(
        f"{s['name']} `{s.get('repo') or s.get('store', '')}`{' @ `' + str(s['commit'])[:12] + '`' if s.get('commit') else ''}"
        f"{' (dirty)' if s.get('dirty') else ''}" for s in doc.get("sources") or [])
    lens = next((s for s in doc.get("sources") or [] if s.get("name") == "lens"), {})
    out: list[str] = [f"# Legacy Requirements: {page.get('name')} ({page.get('id')})", ""]
    out.append("**DRAFT (os-react-rollover, unproven).** Rendered from `requirements.yaml` by the skill's "
               "`scripts/render_and_check.py`; do not edit by hand.")
    out.append(f"**Derived from:** {src}; Lens run `{lens.get('run', '')}`")
    out.append(f"**Baseline:** {doc.get('baseline') or 'none (no release diff; no introduced_in values)'}")
    out.append(f"**Written blind to the mock:** {'yes' if doc.get('written_blind_to_mock') else 'no'}")
    out.append(f"**Layers:** platform; adapters applied: {', '.join(a['name'] for a in adapters if a.get('applied')) or 'none'}; "
               f"not applied: {'; '.join(a['name'] + ' (' + str(a.get('evidence', '')) + ')' for a in adapters if not a.get('applied')) or 'none'}")
    if page.get("sub_pages"):
        out.append("**Sub-pages:** " + "; ".join(
            f"`{s['id']}` {s.get('name', '')}{' (default)' if s.get('default') else ''}" for s in page["sub_pages"]))
    if doc.get("path_aliases"):
        out.append("**Path aliases:** " + "; ".join(f"`{k}` = `{v}`" for k, v in doc["path_aliases"].items()))
    out.append("")

    out += ["## Coverage", "", f"Counted by: {cov.get('counted_by')}. {cov.get('note', '')}".rstrip(), "",
            "| Inventory | Count | Mapped | Uncovered |", "| --- | ---: | ---: | ---: |"]
    for name in ("view_states", "interactive_elements", "handlers_reached", "platform_side_effects",
                 "embedded_web_content_reached"):
        item = cov.get(name)
        if item:
            out.append(f"| {name} | {item['count']} | {item['mapped']} | {item['count'] - item['mapped']} |")
    bos = cov.get("backend_operations") or []
    mapped = sum(1 for b in bos if b.get("used_by"))
    out.append(f"| backend_operations | {len(bos)} | {mapped} | {len(bos) - mapped} (no visible effect) |")
    if cov.get("shared_surfaces_referenced"):
        out.append(f"| shared_surfaces_referenced | {cov['shared_surfaces_referenced']['count']} | referenced | n/a |")
    out += ["", "**Uncovered items:**", ""]
    out += [f"- {u['item']}: {u['reason']}" for u in cov.get("uncovered") or []]
    out += ["", "**Backend operations:**", "", "| ID | Operation | Used by |", "| --- | --- | --- |"]
    for b in bos:
        used = ", ".join(b.get("used_by") or []) or "none: " + esc(b.get("no_visible_effect"))
        out.append(f"| {b['id']} | {esc(b['operation'])} | {used} |")

    out += ["", "## State vocabulary", "", "| State | Visible condition | Source |", "| --- | --- | --- |"]
    out += [f"| `{s['id']}` | {esc(s.get('condition'))} | {esc(s.get('source'))} |" for s in doc.get("state_vocabulary") or []]
    if doc.get("given_vocabulary"):
        out += ["", "**Given conditions (data and role):**", ""]
        out += [f"- `{g['id']}`: {g.get('text', '')}" for g in doc["given_vocabulary"]]

    out += ["", "## Requirements", ""]
    header = ["| ID | Key | Kind | Requirement (EARS) | States | Given | Evidence | Confidence | Hidden | Quirk |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    groups: dict[str, list[dict]] = {}
    for lr in lrs:
        groups.setdefault(lr.get("rule_group") or "", []).append(lr)
    for group, members in groups.items():
        out += ["", f"### Rule group `{group}`", ""] if group else []
        out += header
        for lr in members:
            evidence = "<br>".join(
                f"{e.get('found_by')}: {e.get('source')} `{e.get('path')}`{':' + str(e['lines']) if e.get('lines') else ''}"
                for e in lr.get("evidence") or [])
            extra = []
            if lr.get("effect"):
                extra.append(f"effect: {lr['effect']}")
            if lr.get("boundary"):
                extra.append(f"boundary: {lr['boundary'].get('owned_by')} ({lr['boundary'].get('scope')})")
            if lr.get("applies_to"):
                extra.append(f"applies to: {', '.join(lr['applies_to'])}")
            if lr.get("unknowns"):
                extra.append(f"rests on: {', '.join(lr['unknowns'])}")
            if lr.get("related_unknowns"):
                extra.append(f"related: {', '.join(lr['related_unknowns'])}")
            if lr.get("surface") not in (None, "dashboard"):
                extra.append(f"surface: {lr['surface']}")
            if lr.get("notes"):
                extra.append(f"notes: {lr['notes']}")
            quirk = lr.get("quirk")
            quirk_text = f"{quirk.get('target')}: {quirk.get('reason')}" if isinstance(quirk, dict) else "no"
            statement = esc(lr.get("statement")) + (f"<br><br>_{esc(' · '.join(extra))}_" if extra else "")
            out.append(f"| {lr.get('id')} | `{lr.get('key')}` | {lr.get('kind')} | {statement} | {', '.join(lr.get('states') or [])} | "
                       f"{', '.join(lr.get('given') or []) or '-'} | {esc(evidence)} | {lr.get('confidence')} | "
                       f"{'yes' if lr.get('hidden') else 'no'} | {esc(quirk_text)} |")

    frame = (refs or {}).get("frame")
    if frame:
        out += ["", "## Frame", "", f"Renders inside frame package `{frame.get('package')}` ({esc(frame.get('path', 'not built'))}); "
                f"its chrome and the dialogs the chrome opens are traced there, not here."]
    out += ["", "## Shared surfaces referenced", "", "| Surface | Entry | Shared | Opened by | Display | Host LR | Dossier |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    for ref in (refs or {}).get("surface_refs") or []:
        host = ref.get("host_lr") or ", ".join(lr["id"] for lr in lrs if boundary_owner(lr) == ref.get("surface"))
        out.append(f"| `{ref.get('surface')}` | {ref.get('entry', 'offered')} | {str(ref.get('shared')).lower()} | {esc(opener_text(ref))} | "
                   f"{(ref.get('display') or {}).get('kind')} | {host} | {esc(ref.get('dossier', ''))} |")

    out += ["", "## Unknowns", "", "| ID | Question | Reason | Affects | Status |", "| --- | --- | --- | --- | --- |"]
    for u in unknowns:
        status = u.get("status", "open") + (": " + esc(u["resolution"]) if u.get("resolution") else "")
        status += f" (declined: {esc(u['declined'])})" if u.get("declined") else ""
        out.append(f"| {u['id']} | {esc(u.get('question'))} | `{u.get('reason')}` | {', '.join(u.get('affects') or []) or '-'} | {status} |")

    out += ["", "## Corrections", "", "| LR | Upstream document | How |", "| --- | --- | --- |"]
    out += [f"| {lr['id']} | {esc(lr['corrects'].get('ref'))} | {esc(lr['corrects'].get('how'))} |" for lr in lrs if lr.get("corrects")]
    out += ["", "## Quirks", "", "| LR | Target | Reason |", "| --- | --- | --- |"]
    out += [f"| {lr['id']} | {lr['quirk'].get('target')} | {esc(lr['quirk'].get('reason'))} |" for lr in lrs if isinstance(lr.get("quirk"), dict)]
    out += ["", "## Constraints", "", "| ID | Tag | Text |", "| --- | --- | --- |"]
    out += [f"| {c['id']} | {c.get('tag')} | {esc(c.get('text'))} |" for c in doc.get("constraints") or []]

    inferred = sum(1 for lr in lrs if lr.get("confidence") == "inferred")
    resolved = sum(1 for u in unknowns if u.get("status") == "resolved")
    out += ["", "## Counts", "",
            f"- LRs: {len(lrs)} ({', '.join(f'{k} {kinds[k]}' for k in sorted(kinds))})",
            f"- Confidence: observed {len(lrs) - inferred}, inferred {inferred}",
            f"- Hidden: {sum(1 for lr in lrs if lr.get('hidden'))}; quirks: {sum(1 for lr in lrs if isinstance(lr.get('quirk'), dict))}; "
            f"corrections: {sum(1 for lr in lrs if lr.get('corrects'))}; rule groups: {len([g for g in groups if g])}",
            f"- Unknowns: {len(unknowns)} ({resolved} resolved); constraints: {len(doc.get('constraints') or [])}; "
            f"shared surfaces referenced: {len((refs or {}).get('surface_refs') or [])}", ""]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--check-only", action="store_true", help="do not write 01-legacy-requirements.md")
    parser.add_argument("--partial", action="store_true", help="skip draft stubs; whole-document rules only warn")
    parser.add_argument("--no-citations", action="store_true", help="skip the cited-file and line checks")
    parser.add_argument("--repo-root", action="append", default=[], help="<source name>=<path> for citations")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    out_dir = args.out_dir or args.package
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = load(args.package / "requirements.yaml")
    refs = load(args.package / "surface-refs.yaml")
    nav = load(args.package / "nav-map-entry.yaml")
    rep = Report(partial=args.partial)
    check(doc, refs, rep)
    lrs = doc.get("requirements") or []
    drafts = sum(1 for lr in lrs if lr.get("draft"))
    left = 0 if args.partial else check_final(args.package, {"requirements.yaml": doc, "surface-refs.yaml": refs,
                                                             "nav-map-entry.yaml": nav}, rep)
    overrides = dict(item.split("=", 1) for item in args.repo_root if "=" in item)
    checked, skipped = (0, 0) if args.no_citations else check_citations(doc, args.package, overrides, rep)
    if not args.check_only:
        (out_dir / "01-legacy-requirements.md").write_text(render(doc, refs), encoding="utf-8")
    summary = [
        "requirements.yaml, surface-refs.yaml, nav-map-entry.yaml: parsed with PyYAML safe_load",
        f"mode: {'partial (drafts skipped)' if args.partial else 'final'}; draft LRs remaining: {drafts}"
        + ("" if args.partial else f"; drafts and placeholders left: {left}"),
        f"citations: {checked} checked, {skipped} not resolvable (images, section refs, sources without a path)",
        f"LRs: {len(lrs)}; by kind: {dict(sorted(Counter(lr.get('kind') for lr in lrs).items()))}",
        f"problems: {len(rep.problems)}; warnings: {len(rep.warnings)}",
        *[f"  - {p}" for p in rep.problems],
        *[f"  - {w}" for w in rep.warnings],
    ]
    (out_dir / "self-check.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))
    sys.exit(1 if rep.problems else 0)


if __name__ == "__main__":
    main()
