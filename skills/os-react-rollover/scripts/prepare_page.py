"""Stage 1 prepare: one call per page does every mechanical step before the agent reads anything. Read-only on
every input repo; never touches latest.txt (saved and restored byte for byte around an index).

  1. PyYAML for the validator (installed once into %TEMP%\\pyyaml-rollover when missing)
  2. sai.exe current with the Lens sources (one `dotnet build` only when older); records the Lens branch and commit
  3. the three checkouts: commit, dirty flag, HEAD against origin/dev (local ref; --fetch to update it first)
  4. the shared read-only Lens store for that commit set (built once if missing; a dirty input gets a private one)
  5. the per-solution facts for that store (build_solution_facts.py; built once per commit set)
  6. Lens queries, in parallel: find; coverage for the target, each sub-page, and (for a sub-page) its parent and
     siblings; page dossier (Markdown and JSON) for the target and each sub-page; slots; traces for the primary
     controls
  7. dossier heading indexes with the line ranges of page-owned rows (frame chrome and shared preludes marked)
  8. store extract (extract_page_facts.py), XML literals, BI Viewer decode, batched rg source scan and references
  9. lens-runs/run-NN/README.md, prepare.json, prepare-summary.md; 00-page.md and 02-optimal-context.md prefilled
     (only when absent); then draft_requirements.py (unless --no-draft)

Usage (from anywhere; Windows PowerShell 5.1 is fine, this is one shell call):
  python <skill>/scripts/prepare_page.py --page LocationsPageDefinition --out <package folder>
Options: --solution-repo, --frameworks-repo, --xbr-repo (or `none`), --project (repeat), --config, --os-app-path,
  --code (solution code for page ids; default: the page definition's assembly), --store, --adopt-store, --fetch,
  --text "<visible text>" (repeat), --trace <component> (repeat), --run NN, --workers N, --no-draft, --force-docs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rollover_lib as rl  # noqa: E402
import build_solution_facts as bsf  # noqa: E402
import decode_biviewer  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
AI_SOLUTIONS = rl.LENS_REPO.parent
DEFAULT_REPOS = {
    "solution": AI_SOLUTIONS / "ais-for-worktrees" / "dev-lens",
    "frameworks": AI_SOLUTIONS / "ais-frameworks-worktrees" / "dev-lens",
    "xbr": AI_SOLUTIONS / "xperiflow-business-rules-worktrees" / "dev-lens",
}
PYYAML_TARGET = Path(os.environ.get("TEMP", str(Path.home()))) / "pyyaml-rollover"
INTERACTIVE = {"Button", "ComboBox", "GridView", "TextBox", "BIViewer", "RadioButtonGroup", "DateSelector",
               "SqlTableEditor", "TreeView", "XFSpreadsheet", "FileViewer", "CheckBox", "ListBox", "Image"}
SCAN_PATTERNS = [
    ("message box", r"ShowMessageBox|\.Message\s*=|\.ShowMessage\("),
    ("UI-action stop", r"StopUIAction"),
    ("dialog cancel by result", r"DashboardForDialog\s*="),
    ("session state", r"SetSessionStateValue|GetSessionStateValue|CacheUtil\."),
    ("platform read", r"BRApi\.(Security|Dashboards|Utilities|Database)\."),
    ("row filter", r"DataTable\.Select|\.Select\(\s*\$?\""),
    ("navigation override", r"NavigationLocationOverride|ChangeSelectionChanged(UIAction|Navigation)InDashboard"),
    ("jobs and sequences", r"QueueDataMgmtSequence|StartDataMgmtSequence|ExecuteDataMgmtSequence|PostJobsResourceAsync"),
]
LAYER_PATTERNS = [
    ("fsl", r"__WsNamespacePrefix\.FSL\.|I\w+ComponentBuilder\b|IAccessibilityHelpers|TaskResultExtensions"),
    ("fdf", r"DialogFlow\w*"),
    ("xbr", r"IXperiflow\w+Client|XperiflowSessionInfo"),
    ("fslt", r"IPageDefinition|IInnerOptionDefinition|ISectionDefinition|NavigateSolution"),
]
XML_ATTRS = ("pageCaption", "DialogWidth", "DialogHeight", "displayItems", "selectionChangedUIActionType",
             "selectionChangedTaskType", "selectionChangedNavigationType", "selectionChangedNavigationArgs",
             "selectionChangedSaveType", "selectionChangedPovActionType", "dashboardsToRedraw", "TableName",
             "WhereClause", "AllowInserts", "AllowUpdates", "AllowDeletes", "SaveDataTaskType", "SaveDataTaskArgs",
             "ShowColumnSettingsButton", "AllowSorting", "ShowHeader", "IsMultiSelect")
REF_RE = re.compile(r"(solution|frameworks|xbr):(.+?\.(?:cs|vb|xml)):(\d+)")


def ensure_pyyaml(log: list[str]) -> str:
    try:
        import yaml  # noqa: F401
        return "PyYAML importable"
    except ImportError:
        pass
    if (PYYAML_TARGET / "yaml").exists():
        return f"PyYAML in {PYYAML_TARGET} (render_and_check.py adds it to sys.path)"
    code, _o, err, secs = rl.run([sys.executable, "-m", "pip", "install", "--quiet", "--target", str(PYYAML_TARGET), "pyyaml"])
    if code != 0:
        log.append(f"PyYAML install failed: {err.decode(errors='replace')[-300:]}")
        return "PyYAML missing (install failed)"
    return f"PyYAML installed into {PYYAML_TARGET} ({secs:.0f} s)"


def next_run(out: Path, requested: str | None) -> Path:
    base = out / "lens-runs"
    if requested:
        return base / f"run-{int(requested):02d}"
    n = 1
    while (base / f"run-{n:02d}").exists():
        n += 1
    return base / f"run-{n:02d}"


class Lens:
    def __init__(self, sai: Path, store: Path, config: Path | None, run_dir: Path, workers: int) -> None:
        self.sai, self.store, self.config, self.run_dir, self.workers = sai, store, config, run_dir, workers
        self.log: list[dict] = []

    def one(self, job: tuple[str, str, str, bool]) -> dict:
        verb, key, filename, as_json = job
        cmd = [str(self.sai), "lens", verb, key, "--store", str(self.store)]
        if self.config is not None:
            cmd += ["--config", str(self.config)]
        if as_json:
            cmd.append("--json")
        code, out, err, secs = rl.run(cmd, timeout=900)
        text = out.decode("utf-8", errors="replace")
        (self.run_dir / filename).write_text(text, encoding="utf-8", newline="")
        row = {"cmd": f"sai lens {verb} {key}{' --json' if as_json else ''}", "file": filename, "seconds": round(secs, 1),
               "chars": len(text), "exit": code, "stderr": err.decode(errors="replace").strip()[:300]}
        self.log.append(row)
        return row

    def batch(self, jobs: list[tuple[str, str, str, bool]]) -> list[dict]:
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            return list(pool.map(self.one, jobs))


def resolve_target(store: Path, name: str) -> dict:
    pds = rl.load_jsonl(store, "page_definitions")
    low = name.lower()
    hits = [p for p in pds if low in (p["id"].lower(), p["type"].lower(), rl.short_type(p["type"]).lower())]
    if not hits:
        hits = [p for p in pds if p.get("dashboard_name") and p["dashboard_name"].lower() == low and p["kind"] == "page"]
        hits = [h for h in hits if not h.get("children")] or hits
    if len(hits) > 1:
        hits = [h for h in hits if not h.get("is_framework_code")] or hits
    if len(hits) == 1:
        return {"kind": "page_definition", "def": hits[0], "all": {p["id"]: p for p in pds}}
    if len(hits) > 1:
        raise SystemExit(f"--page {name!r} matches several page definitions: {[rl.short_type(h['type']) for h in hits]}")
    dashboards = {d["name"].lower(): d for d in rl.load_jsonl(store, "dashboards")}
    if low in dashboards:
        return {"kind": "dashboard", "dashboard": dashboards[low], "all": {p["id"]: p for p in pds}}
    by_name = [p for p in pds if (p.get("name") or "").lower() == low or (p.get("detail_page_name") or "").lower() == low]
    raise SystemExit(f"--page {name!r}: no page definition or dashboard of that name. Name matches: "
                     f"{[rl.short_type(p['type']) for p in by_name] or 'none'}. Use a page definition type or a dashboard name.")


def subtree(root: str, dashboards: dict, components: dict, parameters: dict) -> set[str]:
    seen: set[str] = set()
    stack = [root]
    while stack:
        name = stack.pop()
        if name in seen or name not in dashboards:
            continue
        seen.add(name)
        for member in dashboards[name].get("members") or []:
            c = components.get(member) or {}
            expr = c.get("embedded_dashboard_expr") or ""
            target = re.sub(r"^\|!|!\|$", "", expr)
            if expr.startswith("|!") and target in parameters:
                stack += list(parameters[target].get("value_items") or []) + [parameters[target].get("default_value")]
            elif expr:
                stack.append(expr)
    return seen


def own_reached(dossier: dict, own_components: set[str], folders: list[str]) -> tuple[set[str], list[dict], set[str]]:
    """Effect keys reached from the page's own actions and page load; own action rows; call-path members."""
    keys: set[str] = set()
    actions = []
    callers: set[str] = set()
    for a in dossier.get("actions") or []:
        b = a["binding"]
        src = (b.get("source") or {}).get("path", "")
        if b["owner"] in own_components or any(src.startswith(f) for f in folders):
            actions.append(a)
            for e in a.get("effects") or []:
                keys.add(bsf.effect_key(e))
                callers.update(x.split("[")[0] for x in e.get("call_path") or [])
    for e in dossier.get("page_load_effects") or []:
        keys.add(bsf.effect_key(e))
        callers.update(x.split("[")[0] for x in e.get("call_path") or [])
    return keys, actions, callers


def index_dossier(md_path: Path, own_components: set[str], own_keys: set[str], chrome_keys: set[str],
                  chrome_owners: set[str], folders: list[str], own_slots: set[str]) -> dict:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    heads = [(i + 1, len(m.group(1)), m.group(2)) for i, line in enumerate(lines) if (m := re.match(r"^(#{1,3}) (.*)", line))]
    sections = []
    for n, (line, level, title) in enumerate(heads):
        end = next((h[0] - 1 for h in heads[n + 1:] if h[1] <= level), len(lines))
        sections.append({"start": line, "end": end, "level": level, "title": title,
                         "chars": sum(len(x) + 1 for x in lines[line - 1:end])})

    own_loc = {k.split("|", 1)[-1] for k in own_keys}
    chrome_loc = {k.split("|", 1)[-1] for k in chrome_keys}
    for s in sections:
        if s["level"] != 2:
            continue
        own_lines, chrome_lines, total_rows = [], [], 0
        if s["title"].startswith("Q3"):
            for sub in (x for x in sections if x["level"] == 3 and s["start"] < x["start"] <= s["end"]):
                owner = sub["title"].split(" - ", 1)[0].strip()
                sub["owner"] = owner
                cls = "own" if owner in own_components else "chrome" if owner in chrome_owners else "other"
                sub["class"] = cls
                total_rows += 1
                rng = range(sub["start"], sub["end"] + 1)
                (own_lines if cls == "own" else chrome_lines if cls == "chrome" else []).extend(rng)
        elif s["title"].startswith(("Q1", "View states", "Q8", "Coverage")):
            pass
        else:
            block_owner = None
            for i in range(s["start"], s["end"] + 1):
                text = lines[i - 1]
                if not text.startswith(("- ", "| ", "  - ", "### ")) or text.startswith("| ---") or text.startswith("| Container"):
                    continue
                total_rows += 1
                if s["title"].startswith("Q2"):
                    m = re.match(r"- \*\*(\w+)\*\*", text)
                    if m:
                        block_owner = m.group(1) in own_slots
                    if block_owner:
                        own_lines.append(i)
                    continue
                refs = REF_RE.findall(text)
                keys = {f"{p}:{ln}" for _r, p, ln in refs}
                if refs and (keys & own_loc or any(p.startswith(tuple(folders)) for _r, p, _l in refs)):
                    own_lines.append(i)
                elif refs and keys <= chrome_loc:
                    chrome_lines.append(i)
        s["rows"] = total_rows
        s["own_ranges"] = rl.merge_ranges(own_lines)
        s["chrome_ranges"] = rl.merge_ranges(chrome_lines)
        s["own_chars"] = sum(len(lines[i - 1]) + 1 for i in set(own_lines))
        s["chrome_chars"] = sum(len(lines[i - 1]) + 1 for i in set(chrome_lines))
    total = sum(len(x) + 1 for x in lines)
    return {"file": md_path.name, "lines": len(lines), "chars": total, "sections": sections}


def rg(args: list[str]) -> list[str]:
    code, out, _err, _ = rl.run(["rg", "--no-heading", "-n", "--with-filename", "--color", "never", *args], timeout=300)
    return out.decode("utf-8", errors="replace").splitlines() if code in (0, 1) else []


def rel(path: str, root: Path) -> str:
    try:
        return Path(path).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return Path(path).as_posix()


def source_scan(repos: dict, folders: list[str], callee_files: set[str], reached_members: set[str], store_members: list[dict]) -> dict:
    sol = Path(repos["solution"]["path"])
    folder_paths = [str(sol / f) for f in folders if (sol / f).exists()]
    args = []
    for _label, pat in SCAN_PATTERNS + LAYER_PATTERNS:
        args += ["-e", pat]
    hits: dict[str, list[str]] = defaultdict(list)
    lines = rg([*args, "-g", "*.cs", "-g", "*.vb", *folder_paths]) if folder_paths else []
    spans: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for m in store_members:
        src = m.get("source") or {}
        if src.get("repo") == "solution" and src.get("path") in callee_files:
            spans[src["path"]].append((src["line"], f"{rl.short_type(m['containing_type'])}.{m['name']}"))
    callee_abs = [str(sol / f) for f in sorted(callee_files) if (sol / f).exists()]
    callee_args = sum([["-e", pat] for _l, pat in SCAN_PATTERNS], [])
    callee_lines = rg([*callee_args, *callee_abs]) if callee_abs else []
    for kind, raw in (("page", lines), ("callee", callee_lines)):
        for line in raw:
            m = re.match(r"^(.*?):(\d+):(.*)$", line)
            if not m:
                continue
            path, ln, text = rel(m.group(1), sol), int(m.group(2)), m.group(3).strip()
            member = None
            if kind == "callee":
                owners = [name for start, name in sorted(spans.get(path, [])) if start <= ln]
                member = owners[-1] if owners else None
                if member not in reached_members:
                    continue
            for label, pat in SCAN_PATTERNS + LAYER_PATTERNS:
                if re.search(pat, text):
                    hits[label].append(f"{path}:{ln}{' [' + member + ']' if member else ''}  {text[:180]}")
                    break
    return hits


def references(repos: dict, names: list[str], data_options: list[str]) -> dict:
    sol = Path(repos["solution"]["path"])
    out: dict[str, list[str]] = {}
    if not names:
        return out
    args = sum([["-e", n] for n in names], [])
    src_hits = rg(["-F", *args, "-g", "*.cs", "-g", "*.vb", str(sol / "src")]) if (sol / "src").exists() else []
    consts: dict[str, str] = {}
    for line in src_hits:
        m = re.search(r"const\s+string\s+(\w+)\s*=\s*\"(\w+)\"", line)
        if m and m.group(2) in names:
            consts[m.group(1)] = m.group(2)
    const_hits = rg(["-w", *sum([["-e", c] for c in consts], []), "-g", "*.cs", "-g", "*.vb", str(sol / "src")]) if consts else []
    for line in src_hits + const_hits:
        m = re.match(r"^(.*?):(\d+):(.*)$", line)
        if not m:
            continue
        text = m.group(3)
        target = next((n for n in names if n in text), None) or next((consts[c] for c in consts if re.search(rf"\b{c}\b", text)), None)
        if target:
            out.setdefault(target, []).append(f"{rel(m.group(1), sol)}:{m.group(2)}  {text.strip()[:160]}")
    project = sol / "project"
    if data_options and project.exists():
        opt_hits = rg(["-F", "-i", *sum([["-e", f"Option={o}}}"] for o in data_options], []), str(project)])
        for line in opt_hits:
            m = re.match(r"^(.*?):(\d+):(.*)$", line)
            if m:
                opt = next((o for o in data_options if f"option={o.lower()}}}" in m.group(3).lower()), "?")
                out.setdefault(f"data set option {opt}", []).append(f"{rel(m.group(1), sol)}:{m.group(2)}")
    return {k: sorted(set(v)) for k, v in out.items()}


def xml_literals(repos: dict, files: list[tuple[str, str]]) -> list[str]:
    sol = Path(repos["solution"]["path"])
    out = []
    for name, path in files:
        try:
            text = rl.read_text(sol / path)
        except OSError:
            out.append(f"== {name}: unreadable {path}")
            continue
        found = []
        for attr in XML_ATTRS:
            for m in re.finditer(rf'\b{attr}="([^"]*)"|<{attr}>([^<]*)</{attr}>', text):
                value = (m.group(1) if m.group(1) is not None else m.group(2)) or ""
                if value in ("", "False", "None", "NoAction", "NoTask", "Default") and attr not in ("pageCaption",):
                    continue
                found.append(f"  {attr}={value[:240]!r} (line {text[:m.start()].count(chr(10)) + 1})")
        for m in re.finditer(r"<columnFormat[^>]*>|ColumnFormat\w*=\"[^\"]*\"", text):
            found.append(f"  {m.group(0)[:300]} (line {text[:m.start()].count(chr(10)) + 1})")
        out.append(f"== {name} ({path})")
        out += found or ["  (no extra attributes)"]
    return out


def main() -> None:
    rl.utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--page", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--run")
    parser.add_argument("--solution-repo", type=Path, default=DEFAULT_REPOS["solution"])
    parser.add_argument("--frameworks-repo", type=Path, default=DEFAULT_REPOS["frameworks"])
    parser.add_argument("--xbr-repo", default=str(DEFAULT_REPOS["xbr"]), help="path, or `none` for a solution without XBR")
    parser.add_argument("--project", action="append", default=[])
    parser.add_argument("--config", type=Path)
    parser.add_argument("--os-app-path")
    parser.add_argument("--code")
    parser.add_argument("--store", type=Path, help="use this store as-is (still verified against the commits)")
    parser.add_argument("--adopt-store", type=Path, help="copy a matching existing store into the shared scheme first")
    parser.add_argument("--fetch", action="store_true", help="git fetch origin dev in each checkout before comparing")
    parser.add_argument("--text", action="append", default=[], help="visible text to look up (repeat)")
    parser.add_argument("--trace", action="append", default=[], help="extra component to trace (repeat)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-draft", action="store_true")
    parser.add_argument("--force-docs", action="store_true", help="overwrite 00-page.md and 02-optimal-context.md")
    args = parser.parse_args()

    timer = rl.Timer()
    log: list[str] = []
    out = args.out.resolve()
    run_dir = next_run(out, args.run)
    run_dir.mkdir(parents=True, exist_ok=True)

    yaml_note = timer.run("PyYAML check", ensure_pyyaml, log)
    lens_tool = {"repo": str(rl.LENS_REPO), "branch": rl.git(rl.LENS_REPO, "rev-parse", "--abbrev-ref", "HEAD"),
                 "commit": rl.git(rl.LENS_REPO, "rev-parse", "HEAD")}
    sai = timer.run("sai.exe current", rl.ensure_sai, log)

    repo_paths = {"solution": args.solution_repo, "frameworks": args.frameworks_repo,
                  "xbr": None if args.xbr_repo.lower() == "none" else Path(args.xbr_repo)}
    states = {}
    for role, path in repo_paths.items():
        if path is None:
            continue
        if not path.exists():
            raise SystemExit(f"{role} checkout {path} does not exist; pass --{role}-repo (see references/lens-and-scripts.md)")
        states[role] = timer.run(f"git state {role}", rl.repo_state, path, args.fetch)

    variant = rl.index_variant(args.project, args.config, args.os_app_path)
    slug = rl.slugify(args.page)
    if args.adopt_store:
        key = rl.store_key(states, variant)
        timer.run("adopt store", rl.adopt_store, args.adopt_store, states, key)
        log.append(f"adopted {args.adopt_store} as shared store {key}")
    if args.store:
        store = args.store.resolve()
        ok, why = rl.manifest_matches(store, states)
        store_how = f"given (--store); {why}"
        if not ok:
            log.append(f"WARNING: --store does not match the checkouts: {why}")
    else:
        store, store_how = timer.run("store", rl.find_or_build_store, sai, states, variant, args.project, args.config,
                                     args.os_app_path, run_dir, slug, log)
    manifest = json.loads((store / "manifest.json").read_text(encoding="utf-8"))
    rl.write_text(run_dir / "00-manifest.json", json.dumps(manifest, indent=2))

    facts, facts_dir, facts_how = timer.run("solution facts", bsf.ensure, store, Path(states["solution"]["path"]), args.config, log, args.workers)

    target = resolve_target(store, args.page)
    pds = target["all"]
    lens = Lens(sai, store, args.config, run_dir, args.workers)
    if target["kind"] == "page_definition":
        d = target["def"]
        tname = rl.short_type(d["type"])
        children = [pds[c] for c in d.get("children") or [] if c in pds]
        parent = next((p for p in pds.values() if d["id"] in (p.get("children") or [])), None)
        parent_is_page = parent is not None and parent["kind"] == "page"
        primary = [d] + children
        context = ([parent] + [pds[c] for c in parent.get("children") or [] if c in pds and c != d["id"]]) if parent_is_page else []
        primary_keys = [rl.short_type(p["type"]) for p in primary]
        roots = list(dict.fromkeys(p.get("dashboard_name") for p in primary if p.get("dashboard_name")))
    else:
        dash = target["dashboard"]
        tname = dash["name"]
        primary, context, children, parent, parent_is_page = [], [], [], None, False
        primary_keys = [tname]
        roots = [tname]

    (run_dir / "json").mkdir(exist_ok=True)
    rl.write_text(run_dir / "json" / ".gitignore", "# dossier JSON for the scripts (MBs, reproducible from the store)\n*\n")
    jobs = [("find", tname, f"01-find-{tname}.md", False)]
    for key in primary_keys:
        jobs += [("coverage", key, f"02-coverage-{key}.md", False), ("page", key, f"03-page-{key}.md", False),
                 ("page", key, f"json/03-page-{key}.json", True)]
    for p in context:
        key = rl.short_type(p["type"])
        jobs.append(("coverage", key, f"02-coverage-{key}.md", False))
    for root in roots:
        jobs.append(("slots", root, f"04-slots-{root}.md", False))
    began = time.perf_counter()
    lens.batch(jobs)
    timer.add("Lens queries wave 1", time.perf_counter() - began, f"{len(jobs)} queries, {args.workers} workers")

    dossiers = {}
    for key in primary_keys:
        record, repaired = rl.loads_lenient((run_dir / "json" / f"03-page-{key}.json").read_text(encoding="utf-8"))
        dossiers[key] = record or {}
        if repaired:
            log.append(f"03-page-{key}.json: repaired {repaired} line(s) with unescaped quotes (Lens v0 JSON bug)")
        if record is None:
            log.append(f"WARNING: 03-page-{key}.json is empty or unreadable; own-row ranges and stubs for it are missing")

    store_rows = {n: rl.load_jsonl(store, n) for n in ("dashboards", "components", "parameters", "members")}
    dashboards = {x["name"]: x for x in store_rows["dashboards"]}
    components = {x["name"]: x for x in store_rows["components"]}
    parameters = {x["name"]: x for x in store_rows["parameters"]}
    dash_of = defaultdict(list)
    for dname, dsh in dashboards.items():
        for m in dsh.get("members") or []:
            dash_of[m].append(dname)

    folders = sorted({str(Path(p["source"]["path"]).parent.as_posix()) + "/" for p in primary})
    page_info = facts["pages"].get(primary[0]["id"]) if primary else None
    family = page_info["family"] if page_info else tname
    surface_targets, frame_dialogs = set(), set()
    for dsr in dossiers.values():
        for c in dsr.get("components") or []:
            if c.get("dashboard_for_dialog"):
                (frame_dialogs if c.get("is_framework_copy") else surface_targets).add(c["dashboard_for_dialog"])
        frame_dialogs |= {(b.get("detail") or {}).get("WithDashboardForDialog") for b in dsr.get("c_sharp_bindings") or []
                          if not (b.get("source") or {}).get("path", "").startswith(tuple(folders))} - {None}
        for e in dsr.get("page_load_effects") or []:
            if e["kind"] == "navigation_override":
                surface_targets.add(e["target"])
        for a in dsr.get("actions") or []:
            if (a["binding"].get("source") or {}).get("path", "").startswith(tuple(folders)) or a["binding"]["owner"] in components:
                for e in a.get("effects") or []:
                    if e["kind"] == "dialog_launch" and re.fullmatch(r"\w+", e.get("target") or "") and e["target"] in dashboards \
                            and (e.get("source") or {}).get("path", "").startswith(tuple(folders)):
                        surface_targets.add(e["target"])
    frame_dialogs -= surface_targets
    surfaces = []
    shared_dash: set[str] = set()
    for t in sorted(surface_targets):
        h = facts["dialog_hosts"].get(t) or {}
        others = [f for f in h.get("families") or [] if f != family]
        signals = (["1"] if others else []) + (["2"] if h.get("framework_copy") else [])
        entry = "swapped_in" if "swapped_in" in (h.get("entry") or []) else "offered"
        shared = "true" if signals else "unknown (one page family hosts it)"
        surfaces.append({"surface": t, "entry": entry, "shared": shared, "signals": signals,
                         "other_hosts": others, "maintenance_unit": h.get("maintenance_unit"), "source": h.get("source")})
        if signals:
            shared_dash |= subtree(t, dashboards, components, parameters)

    own_dash: set[str] = set()
    for root in roots:
        own_dash |= subtree(root, dashboards, components, parameters)
    for dsr in dossiers.values():
        own_dash |= {x["name"] for x in dsr.get("dashboards") or []}
    for s in surfaces:
        if s["shared"] != "true":
            own_dash |= subtree(s["surface"], dashboards, components, parameters)
    own_dash -= shared_dash
    own_components = {c for d_ in own_dash for c in dashboards.get(d_, {}).get("members") or []
                      if c in components and not components[c].get("is_framework_copy")}
    own_adapters = {a for c in own_components for a in components[c].get("adapters") or []}
    own_owners = own_components | own_adapters
    framework_components = {c for d_ in own_dash for c in dashboards.get(d_, {}).get("members") or []
                            if c in components and components[c].get("is_framework_copy")}

    section_key = page_info["section_key"] if page_info else None
    chrome = facts["frame_chrome"].get(section_key or "", {})
    chrome_keys, chrome_owners = set(chrome.get("effect_keys") or []), set(chrome.get("action_owners") or [])

    own_keys, own_actions, reached = set(), [], set()
    for key, dsr in dossiers.items():
        k, a, r = own_reached(dsr, own_owners, folders)
        own_keys |= k - chrome_keys
        own_actions += a
        reached |= r
    own_slots = {s["parameter"] for dsr in dossiers.values() for s in dsr.get("slots") or []
                 if set(s.get("rendered_by") or []) & own_components}

    by_owner = defaultdict(list)
    for a in own_actions:
        by_owner[a["binding"]["owner"]].append(a)
    trace_targets = []
    for owner, acts in by_owner.items():
        comp = components.get(owner, {})
        if owner not in components:
            continue
        if len({a["binding"]["id"] for a in acts}) > 1 or comp.get("type") in ("GridView", "BIViewer", "SqlTableEditor", "TreeView") \
                or any(a.get("boundaries") for a in acts):
            trace_targets.append(owner)
    trace_targets = list(dict.fromkeys(sorted(trace_targets)[:8] + args.trace))
    began = time.perf_counter()
    lens.batch([("trace", c, f"05-trace-{c}.md", False) for c in trace_targets])
    timer.add("Lens traces wave 2", time.perf_counter() - began, f"{len(trace_targets)} traces")

    indexes = []
    for key in primary_keys:
        indexes.append(timer.run(f"index {key}", index_dossier, run_dir / f"03-page-{key}.md", own_owners, own_keys,
                                 chrome_keys, chrome_owners, folders, own_slots))

    extract_roots = roots + sorted(s["surface"] for s in surfaces if s["shared"] != "true") + sorted(
        s["surface"] for s in surfaces if s["shared"] == "true")
    code, eout, eerr, esecs = rl.run([sys.executable, str(SCRIPTS / "extract_page_facts.py"), str(store), *extract_roots])
    rl.write_text(run_dir / "06-page-own-facts.txt", eout.decode("utf-8", errors="replace") + eerr.decode("utf-8", errors="replace"))
    timer.add("extract_page_facts.py", esecs, f"{len(extract_roots)} roots")

    xml_files = [(n, components[n]["source"]["path"]) for n in sorted(own_components)] + \
                [(n, dashboards[n]["source"]["path"]) for n in sorted(own_dash) if n in dashboards]
    bound = sorted({components[c].get("bound_parameter") for c in own_components if components[c].get("bound_parameter")} - {None})
    xml_files += [(p, parameters[p]["source"]["path"]) for p in bound if p in parameters]
    xml_out = timer.run("XML literals", xml_literals, states, xml_files)
    rl.write_text(run_dir / "07-xml-literals.txt", "\n".join(xml_out) + "\n")

    bivs = [c for c in sorted(own_components) if components[c].get("type") == "BIViewer"]
    if bivs:
        began = time.perf_counter()
        import io
        import contextlib
        buf = io.StringIO()
        sol = Path(states["solution"]["path"])
        with contextlib.redirect_stdout(buf):
            for c in bivs:
                try:
                    decode_biviewer.decode_file(Path(rl.lp(sol / components[c]["source"]["path"])))
                except Exception as exc:  # report and continue: one bad layout must not stop the prepare
                    print(f"== {c}: decode failed: {exc}")
        rl.write_text(run_dir / "08-biviewer.txt", buf.getvalue())
        timer.add("BI Viewer decode", time.perf_counter() - began, f"{len(bivs)} components")

    effect_files = set()
    for a in own_actions:
        for e in a.get("effects") or []:
            src = e.get("source") or {}
            if src.get("repo") == "solution" and not src.get("path", "").startswith(tuple(folders)):
                effect_files.add(src["path"])
    scan_folders = folders or sorted({str(Path(h["source"]["path"]).parent.as_posix()) + "/" for a in own_actions
                                      for h in a.get("handlers") or [] if (h.get("source") or {}).get("repo") == "solution"})
    if not folders:
        log.append(f"no page folder (dashboard target): source scan covers the handler folders {scan_folders or 'none'}")
    scan = timer.run("rg source scan", source_scan, states, scan_folders, effect_files, reached, store_rows["members"])
    lines = []
    for label, _pat in SCAN_PATTERNS + LAYER_PATTERNS:
        lines.append(f"== {label} ({len(scan.get(label, []))})")
        lines += [f"  {h}" for h in scan.get(label, [])[:60]]
    rl.write_text(run_dir / "09-source-scan.txt", "\n".join(lines) + "\n")

    ref_names = sorted(set(roots) | {s["surface"] for s in surfaces} | {p.get("dashboard_name") for p in primary if p.get("dashboard_name")})
    data_options = sorted({(a["binding"].get("options") or {}).get("option") for a in own_actions
                           if a["binding"].get("event") == "data_set" and (a["binding"].get("options") or {}).get("option")})
    refs = timer.run("rg references", references, states, ref_names, data_options)
    lines = []
    for name, hits in refs.items():
        lines.append(f"== {name} ({len(hits)})")
        lines += [f"  {h}" for h in hits[:80]]
    rl.write_text(run_dir / "10-references.txt", "\n".join(lines) + "\n")

    texts = list(dict.fromkeys(args.text + [x for p in primary for x in (p.get("detail_page_name"), p.get("name")) if x]))
    vt_lines = (facts_dir / "visible-text.tsv").read_text(encoding="utf-8").splitlines()[1:]
    lookups = {t: [ln for ln in vt_lines if t.lower() in ln.split("\t")[0].lower()][:12] for t in texts}

    code_name = args.code or (primary[0].get("assembly") if primary else None) or "SOL"
    loc = (page_info or {}).get("location") or {}
    nums = [loc.get(k) for k in ("section", "inner_option", "page", "sub_page") if loc.get(k) is not None]
    page_id = f"{code_name}:{'.'.join(str(n) for n in nums)}" if nums else f"{dashboards.get(tname, {}).get('workspace', code_name)}:{roots[0] if roots else tname}"
    sub_pages = []
    for c in children:
        cinfo = facts["pages"].get(c["id"]) or {}
        cl = cinfo.get("location") or {}
        cnums = [cl.get(k) for k in ("section", "inner_option", "page", "sub_page") if cl.get(k) is not None]
        sub_pages.append({"id": f"{code_name}:{'.'.join(str(n) for n in cnums)}" if cnums else rl.short_type(c["type"]),
                          "name": c.get("name"), "type": rl.short_type(c["type"]), "root_dashboard": c.get("dashboard_name"),
                          "page_number": c.get("page_number"), "default": str(c.get("page_number")) == "1",
                          "source": f"{c['source']['path']}:{c['source']['line']}"})

    nav_chain = []
    cur = primary[0]["id"] if primary else None
    nav_by_id = {n["id"]: n for n in facts["navigation"]}
    while cur and cur in nav_by_id:
        nav_chain.append(nav_by_id[cur])
        cur = next((pid for pid, p in pds.items() if cur in (p.get("children") or [])), None)
    if nav_chain and nav_chain[-1]["kind"] == "inner_option":
        sec_num = (nav_chain[-1].get("location") or {}).get("section")
        sec = next((n for n in facts["navigation"] if n["kind"] == "section" and (n.get("location") or {}).get("section") == sec_num and sec_num), None)
        if sec:
            nav_chain.append(sec)

    layers = []
    pd_quote = (primary[0]["source"].get("quote") if primary else "") or ""
    implements = pd_quote.split(":", 1)[1].strip() if ":" in pd_quote else "a page definition"
    layers.append({"name": "fslt", "applied": bool(primary),
                   "evidence": f"{tname} implements {implements} ({primary[0]['source']['path']}:{primary[0]['source']['line']})"
                   if primary else "no page definition: platform dashboard"})
    for name in ("fsl", "fdf", "xbr"):
        hits = sorted(scan.get(name, []), key=lambda h: (" using " in f" {h.split('  ', 1)[-1]}", h))
        if name == "xbr" and not hits:
            xf = [a for a in own_actions for e in a.get("effects") or [] if e["kind"] == "xperiflow_call"]
            hits = [f"{e['source']['path']}:{e['source']['line']}  {e['target']}" for a in xf[:1] for e in a["effects"] if e["kind"] == "xperiflow_call"][:3]
        layers.append({"name": name, "applied": bool(hits), "evidence": "; ".join(h.split("  ")[0] for h in hits[:4]) or
                       "no structural hit in the page folder or the handler files its own bindings reach",
                       "scope": "page folder and the handler files its own bindings reach"})
    langs = Counter(Path(p).suffix for p in effect_files | {p["source"]["path"] for p in primary})
    handler_services = sorted({h["id"].split(":")[2] for a in own_actions for h in a.get("handlers") or [] if h["id"].count(":") >= 3})
    join_counts = Counter(a.get("join_status") for a in own_actions)

    def cov_row(key: str) -> dict:
        cov = (dossiers.get(key) or {}).get("coverage") or {}
        unknowns = cov.get("unknowns_by_reason") or {}
        own_holes = []
        for reason, items in unknowns.items():
            for item in items:
                if any(f in item for f in folders) or any(c in item for c in own_components):
                    own_holes.append(f"{reason}: {item[:220]}")
        return {"query": key, "bindings": cov.get("bindings"), "matched": cov.get("bindings_matched"),
                "deferred": cov.get("bindings_deferred"), "unmatched": cov.get("bindings_unmatched"),
                "match_pct": cov.get("binding_match_percent"), "slots": f"{cov.get('slot_writes_resolved')}/{cov.get('slot_writes')}",
                "states": cov.get("states_explored"), "state_limit": cov.get("state_search_hit_limit"),
                "unknowns": {r: len(v) for r, v in unknowns.items()}, "own_holes": own_holes}
    coverage = [cov_row(k) for k in primary_keys]
    for p in context:
        key = rl.short_type(p["type"])
        text = (run_dir / f"02-coverage-{key}.md").read_text(encoding="utf-8")
        m = re.search(r"matched to a handler: ([\d.]+)% \((\d+) of (\d+)", text)
        coverage.append({"query": key, "context": True, "match_pct": float(m.group(1)) if m else None,
                         "matched": int(m.group(2)) if m else None, "bindings": int(m.group(3)) if m else 0})

    prep = {
        "schema": "rollover-prepare/v0", "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "page_arg": args.page,
        "target": {"kind": target["kind"], "type": tname, "page_id": page_id, "name": primary[0].get("name") if primary else tname,
                   "detail_page_name": primary[0].get("detail_page_name") if primary else None, "code": code_name,
                   "root_dashboards": roots, "folders": folders, "parent": rl.short_type(parent["type"]) if parent else None,
                   "parent_is_page": parent_is_page, "sub_pages": sub_pages, "location": loc, "family": family,
                   "source": f"{primary[0]['source']['path']}:{primary[0]['source']['line']}" if primary else None,
                   "maintenance_unit": next((dashboards[r].get("maintenance_unit") for r in roots if r in dashboards), None),
                   "workspace": next((dashboards[r].get("workspace") for r in roots if r in dashboards), None)},
        "sources": states, "lens_tool": lens_tool, "store": str(store), "store_how": store_how,
        "solution_facts": str(facts_dir), "solution_facts_how": facts_how, "run_dir": str(run_dir),
        "run_rel": run_dir.relative_to(out).as_posix(), "primary_keys": primary_keys,
        "own_components": sorted(own_components), "own_adapters": sorted(own_adapters),
        "framework_components": sorted(framework_components),
        "own_component_types": dict(Counter(components[c].get("type") for c in own_components).most_common()),
        "own_dashboards": sorted(own_dash), "own_slots": sorted(own_slots), "surfaces": surfaces,
        "frame_dialogs": sorted(frame_dialogs), "section_key": section_key,
        "frame": {"section_key": section_key, "pages_in_section": chrome.get("pages"), "chrome_owners": sorted(chrome_owners)},
        "own_actions": [{"owner": a["binding"]["owner"], "raw": a["binding"]["raw"], "event": a["binding"]["event"],
                         "join": a.get("join_status"), "query": None,
                         "source": f"{a['binding']['source']['path']}:{a['binding']['source']['line']}"} for a in own_actions],
        "traces": trace_targets, "layers": layers, "code_language": "VB.NET" if langs.get(".vb") else "C#",
        "handler_services": handler_services, "navigation_chain": nav_chain, "coverage": coverage,
        "dossier_index": indexes, "scan_counts": {k: len(v) for k, v in scan.items()}, "references": {k: len(v) for k, v in refs.items()},
        "data_set_options": data_options, "visible_text": lookups, "lens_queries": lens.log, "log": list(dict.fromkeys(log)),
    }
    timer.add("total so far", timer.total())
    prep["timings"] = [{"step": s, "seconds": round(t, 1), "note": n} for s, t, n in timer.rows]
    rl.write_text(run_dir / "prepare.json", json.dumps(prep, indent=1))
    write_docs(prep, out, run_dir, args, yaml_note, join_counts)

    if not args.no_draft:
        began = time.perf_counter()
        code, dout, derr, _ = rl.run([sys.executable, str(SCRIPTS / "draft_requirements.py"), str(out), "--run", run_dir.name])
        timer.add("draft_requirements.py", time.perf_counter() - began)
        print(dout.decode("utf-8", errors="replace").strip())
        if code != 0:
            print(derr.decode("utf-8", errors="replace")[-1500:])
    total = timer.total()
    prep["timings"] = [{"step": s, "seconds": round(t, 1), "note": n} for s, t, n in timer.rows if s != "total so far"]
    prep["total_seconds"] = round(total, 1)
    rl.write_text(run_dir / "prepare.json", json.dumps(prep, indent=1))
    write_docs(prep, out, run_dir, args, yaml_note, join_counts, final=True)
    print(f"prepare done in {total:.0f} s -> {run_dir / 'prepare-summary.md'}")


def write_docs(prep: dict, out: Path, run_dir: Path, args, yaml_note: str, join_counts: Counter, final: bool = False) -> None:
    t = prep["target"]
    S = []
    S += [f"# Prepare summary: {t['name']} (`{t['page_id']}`)", "",
          f"Generated by `scripts/prepare_page.py` at {prep['created_at']}; total {prep.get('total_seconds', '...')} s in one shell call. "
          "Read this file, then only the ranges under **Read next**. Every count here is mechanical; the judgment is yours.", ""]
    S += ["## Sources and store", "", "| Repo | Commit | Dirty | HEAD = origin/dev (local ref) | Path |", "| --- | --- | --- | --- | --- |"]
    for role, st in prep["sources"].items():
        S.append(f"| {role} | `{st['commit'][:12]}` | {st['dirty']} | {st['at_origin_dev']} | `{st['path']}` |")
    lt = prep["lens_tool"]
    S += ["", f"- Lens: `{lt['branch']}` at `{lt['commit'][:12]}`; store `{prep['store']}` ({prep['store_how']}); solution facts "
          f"`{prep['solution_facts']}` ({prep['solution_facts_how']}). {yaml_note}."]
    for line in prep["log"]:
        S.append(f"- {line}")
    S += ["", "## Identity", "",
          f"- Target `{t['type']}` ({t['kind']}), page id `{t['page_id']}`, name \"{t['name']}\", heading (DetailPageName) \"{t['detail_page_name']}\", "
          f"source `{t['source']}`; location {t['location']}.",
          f"- Root dashboards: {', '.join(f'`{r}`' for r in t['root_dashboards'])}; page folder(s): {', '.join(f'`{f}`' for f in t['folders'])}; "
          f"parent `{t['parent']}`{' (a page: this target is a sub-page)' if t['parent_is_page'] else ''}."]
    for sp in t["sub_pages"]:
        S.append(f"- Sub-page `{sp['id']}` {sp['name']} (`{sp['type']}`, root `{sp['root_dashboard']}`, PageNumber {sp['page_number']}) `{sp['source']}`")
    S += ["", "## Coverage (from the dossier JSON; context rows are the parent and siblings, row 46)", "",
          "| Query | Bindings | Matched | Deferred | Unmatched | Match % | Slots resolved | States | Unknowns by reason |",
          "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | --- |"]
    holes = []
    for c in prep["coverage"]:
        if c.get("context"):
            S.append(f"| {c['query']} (context) | {c['bindings']} | {c['matched']} | | | {c['match_pct']} | | | |")
            continue
        S.append(f"| {c['query']} | {c['bindings']} | {c['matched']} | {c['deferred']} | {c['unmatched']} | {c['match_pct']} | "
                 f"{c['slots']} | {c['states']}{' (bounded)' if c['state_limit'] else ''} | "
                 f"{', '.join(f'{k} {v}' for k, v in c['unknowns'].items())} |")
        holes += [h for h in c["own_holes"] if h not in holes]
    runtime_writes = [h for h in holes if h.startswith("write_value_runtime")]
    other_holes = [h for h in holes if not h.startswith("write_value_runtime")]
    S += ["", f"**Page-owned holes** (unknown items naming the page folder or an own component; the rest is frame or shared): "
          f"{len(other_holes)} plus {len(runtime_writes)} `write_value_runtime` writes (runtime data; an unknown only when the "
          "value decides what the user sees)", ""]
    S += [f"- {h}" for h in other_holes[:15]] + ([f"- ... {len(other_holes) - 15} more in the coverage files"] if len(other_holes) > 15 else [])
    S += ["", "## Layers (structural candidates; confirm each and record the scope)", ""]
    for layer in prep["layers"]:
        S.append(f"- **{layer['name']}** applied: {str(layer['applied']).lower()} - {layer['evidence']}")
    S.append(f"- Code language {prep['code_language']}; handler services reached by own bindings: {', '.join(prep['handler_services']) or 'none'}; "
             f"own action joins: {dict(join_counts)}.")
    S += ["", "## Frame and surfaces", "",
          f"- Frame: FSLT section `{prep['frame']['section_key']}` ({prep['frame']['pages_in_section']} pages); "
          f"{len(prep['frame']['chrome_owners'])} chrome action owners are skipped in the ranges below "
          f"(`{Path(prep['solution_facts']).name}/frame-chrome.md`)." if prep["frame"]["section_key"] else
          "- Frame: no FSLT section; the frame is the dashboard that hosts the root dashboard (find it in `10-references.txt`)."]
    for s in prep["surfaces"]:
        S.append(f"- `{s['surface']}`: entry {s['entry']}; shared {s['shared']}; signals {s['signals'] or 'none'}; other host families "
                 f"{', '.join(s['other_hosts'][:6]) or 'none'}; MU {s['maintenance_unit']}")
    if prep["frame_dialogs"]:
        S.append(f"- Frame dialogs (opened by chrome or framework-copy controls; the frame package's, not the page's): "
                 f"{', '.join(f'`{d}`' for d in prep['frame_dialogs'])}")
    S += ["", "## Navigation chain (static; re-verify each guard citation in source)", ""]
    for n in prep["navigation_chain"]:
        S.append(f"- {n['kind']} `{n['type']}` {n.get('name') or ''} {n.get('location')}: runs on {n['runs_on']} (`{n['source']}`)")
        for g in n["guards"]:
            S.append(f"  - guard `{g['function']}` -> {g['message']!r} when `{g['when'][:160]}` at `{g['source']}`")
    S += ["", "## Own components and actions", "",
          f"- {len(prep['own_components'])} own components by type: {prep['own_component_types']}; "
          "framework-copy components in own dashboards: " + str(len(prep["framework_components"])),
          f"- {len(prep['own_actions'])} own actions; traced: {', '.join(prep['traces']) or 'none'}"]
    for a in prep["own_actions"][:40]:
        S.append(f"  - `{a['owner']}` {a['event']} `{a['raw'][:110]}` ({a['join']}) `{a['source']}`")
    S += ["", "## Source scan and references (leads for the source-only pass; not facts until you read the lines)", ""]
    S.append("- " + "; ".join(f"{k} {v}" for k, v in prep["scan_counts"].items()) + " -> `09-source-scan.txt`")
    S.append("- References to the page's dashboards and data sets: " + "; ".join(f"{k} {v}" for k, v in prep["references"].items()) + " -> `10-references.txt`")
    if prep["visible_text"]:
        S += ["", "## Visible text lookups (`visible-text.tsv` in the solution facts)", ""]
        for text, hits in prep["visible_text"].items():
            S.append(f"- \"{text}\": {len(hits)} hit(s)")
            S += [f"  - {h[:220]}" for h in hits[:6]]
    S += ["", "## Read next (in this order, with the Read tool, by line range)", ""]
    run_rel = prep["run_rel"]
    n = 1
    for idx in prep["dossier_index"]:
        S.append(f"{n}. `{run_rel}/{idx['file']}` ({idx['chars']:,} chars): " + "; ".join(
            f"{s['title'].split('.')[0] if s['title'].startswith('Q') else s['title']} "
            + (f"{s['start']}-{s['end']}" if s['title'].startswith(('Coverage', 'Q1', 'Page load')) or not s.get('own_ranges') else rl.fmt_ranges(s['own_ranges'], 8))
            for s in idx["sections"] if s["level"] == 2 and not s["title"].startswith(("Q8", "View states"))
            and (s['title'].startswith(('Coverage', 'Q1', 'Page load', 'Q2', 'Q4')) or s.get('own_ranges'))))
        n += 1
    for f, why in (("06-page-own-facts.txt", "own components with text, tooltips, UI actions, dialogs, dialog hosts"),
                   ("07-xml-literals.txt", "captions, grid formats, save and navigation attributes"),
                   ("08-biviewer.txt", "BI Viewer items and bindings"), ("09-source-scan.txt", "source-only leads"),
                   ("10-references.txt", "who else references the page's dashboards and data sets")):
        if (run_dir / f).exists():
            S.append(f"{n}. `{run_rel}/{f}`: {why}")
            n += 1
    S.append(f"{n}. The page's view-model, page definitions, and helpers whole (the folder above); then the `requirements.yaml` stubs.")
    S += ["", "Skip: Q8, View states (unless a dialog-order question comes up), `--json` files (scripts read them), "
          "and every Q3 heading not listed (frame chrome, shared surfaces).", "", "## Timings", "", "| Step | Seconds | Note |", "| --- | ---: | --- |"]
    S += [f"| {r['step']} | {r['seconds']} | {r['note']} |" for r in prep["timings"]]
    S += ["", "| Lens query | Seconds | Chars | File |", "| --- | ---: | ---: | --- |"]
    S += [f"| `{q['cmd']}` | {q['seconds']} | {q['chars']:,} | `{q['file']}`{' exit ' + str(q['exit']) if q['exit'] else ''} |" for q in prep["lens_queries"]]
    rl.write_text(run_dir / "prepare-summary.md", "\n".join(S) + "\n")

    D = ["# Dossier heading index", "", "Per section: lines, characters, and the page-owned rows (own components, the page folder, "
         "effects its own actions reach). Chrome = rows present on most pages of the section.", ""]
    for idx in prep["dossier_index"]:
        D += [f"## `{idx['file']}`: {idx['lines']} lines, {idx['chars']:,} chars", "",
              "| Section | Lines | Chars | Rows | Own ranges | Own chars | Chrome chars |", "| --- | --- | ---: | ---: | --- | ---: | ---: |"]
        for s in idx["sections"]:
            if s["level"] == 2:
                D.append(f"| {s['title'][:60]} | {s['start']}-{s['end']} | {s['chars']:,} | {s.get('rows', '')} | "
                         f"{rl.fmt_ranges(s.get('own_ranges') or [], 20)} | {s.get('own_chars', 0):,} | {s.get('chrome_chars', 0):,} |")
            elif s.get("class"):
                D.append(f"| &nbsp;&nbsp;{s['class']}: {s['owner'][:70]} | {s['start']}-{s['end']} | {s['chars']:,} | | | | |")
        D.append("")
    rl.write_text(run_dir / "dossier-index.md", "\n".join(D) + "\n")

    R = [f"# Lens run {run_dir.name}: {t['name']}", "", f"Written by `scripts/prepare_page.py` ({prep['created_at']}). Store `{prep['store']}` "
         f"({prep['store_how']}); `latest.txt` never changed by this run (saved and restored byte for byte around any index).", "",
         f"Lens tool: `{lt['repo']}` `{lt['branch']}` at `{lt['commit'][:12]}`; `sai.exe` called directly.", "", "## Commands", "", "```"]
    R += [f"sai lens {q['cmd'][9:]} --store <store>   # {q['file']} ({q['seconds']} s)" for q in prep["lens_queries"]]
    R += [f"python extract_page_facts.py <store> {' '.join(t['root_dashboards'])} ...   # 06-page-own-facts.txt", "```", "",
          "Other files: `07-xml-literals.txt`, `08-biviewer.txt` (if any BI Viewer), `09-source-scan.txt`, `10-references.txt`, "
          "`dossier-index.md`, `prepare.json` (machine-readable), `prepare-summary.md`.", ""]
    rl.write_text(run_dir / "README.md", "\n".join(R) + "\n")

    if not final:
        return
    page_md = out / "00-page.md"
    if args.force_docs or not page_md.exists():
        srcs = "\n".join(f"| `{r}` | `{s['commit']}` | {'dirty' if s['dirty'] else 'clean'}; HEAD = origin/dev: {s['at_origin_dev']} | `{s['path']}` |"
                         for r, s in prep["sources"].items())
        layers = "\n".join(f"| {x['name']} | TODO(agent): confirm {str(x['applied']).lower()} | {x['evidence']} |" for x in prep["layers"])
        surf = "\n".join(f"| `{s['surface']}` | {s['shared']} | {s['entry']} | TODO(agent) |" for s in prep["surfaces"]) or "| none | | | |"
        timing = "\n".join(f"| prepare | {r['step']}: {r['seconds']} s |" for r in prep["timings"])
        rl.write_text(page_md, f"""# {t['name']} (`{t['page_id']}`): legacy page dossier, stage 1

> **DRAFT.** Produced by the `os-react-rollover` skill (stage 1), which is unproven: it is trusted only after three diverse pages each score 0 wrong.

**Status:** TODO(agent)
**Written blind to the mock:** TODO(agent): yes, and how
**Prepared by:** `scripts/prepare_page.py` ({prep['created_at']}, {prep.get('total_seconds')} s); summary `{prep['run_rel']}/prepare-summary.md`

## 1. Identity

| Item | Value | Evidence |
| --- | --- | --- |
| Page id | `{t['page_id']}` ({t['location']}) | `{t['source']}` |
| Definition | `{t['type']}` | `{t['source']}` |
| Sub-pages | {'; '.join(f"`{s['id']}` {s['name']}" for s in t['sub_pages']) or 'none'} | |
| Root dashboards | {', '.join(f'`{r}`' for r in t['root_dashboards'])} | |
| Heading | "{t['detail_page_name']}" (DetailPageName) | TODO(agent): LR id |

## 2. Layers

| Layer | Applied | Structural evidence (from prepare; confirm) |
| --- | --- | --- |
| platform | yes | always |
{layers}

Code language {prep['code_language']}; handler services {', '.join(prep['handler_services']) or 'none'}.

## 3. Frame and shared surfaces

| Surface | Shared | Entry | Host LR |
| --- | --- | --- | --- |
{surf}

## 4. Sources and commits

| Repo | Commit | State | Path |
| --- | --- | --- | --- |
{srcs}
| Lens | `{lt['commit']}` | `{lt['branch']}` | store `{prep['store']}` ({prep['store_how']}) |

## 5. Checklist

```
- [ ] 1. Resolve page identity
- [ ] 2. Detect layers
- [ ] 3. Check coverage first (page and each sub-page)
- [ ] 4. Read the dossier in recipe order
- [ ] 5. Reference the frame and shared surfaces; do not trace them
- [ ] 6. Trace the page's own handlers; read its view-model whole; source-only pass
- [ ] 7. Resolve navigation; write the nav-map entry
- [ ] 8. Fill the LR stubs and add the source-only LRs in requirements.yaml
- [ ] 9. Record unknowns, corrections, coverage; render; self-check
- [ ] 10. Record findings in ledger.md and skill-feedback.md
```

Manual checks: TODO(agent)

## 6. Run log

| Time | Step |
| --- | --- |
{timing}
| TODO(agent) | reads, source-only pass, YAML, self-check rounds |
""")
    ctx = out / "02-optimal-context.md"
    if args.force_docs or not ctx.exists():
        rows = []
        for idx in prep["dossier_index"]:
            own = sum(s.get("own_chars", 0) for s in idx["sections"] if s["level"] == 2)
            chrome_c = sum(s.get("chrome_chars", 0) for s in idx["sections"] if s["level"] == 2)
            rows.append(f"| `{idx['file']}` | {idx['chars']:,} | ~{idx['chars'] // 4:,} | {own:,} | {chrome_c:,} ({100 * chrome_c // max(idx['chars'], 1)}%) |")
        rl.write_text(ctx, f"""# Optimal context: {t['name']}

Filled by `scripts/prepare_page.py` from the dossier index; the agent adds only what it read outside the recommended ranges.

| Dossier | Chars | Tokens (chars/4) | Page-owned chars | Chrome chars |
| --- | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

Recommended reads: `{prep['run_rel']}/prepare-summary.md` "Read next". Per-section ranges: `{prep['run_rel']}/dossier-index.md`.

## Reads outside the recommended ranges

TODO(agent): list each (file, lines, why), or write "none".
""")


if __name__ == "__main__":
    main()
