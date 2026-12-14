"""Per-solution facts, built once per commit set and cached next to the shared Lens store. Read-only.

Writes <store>.solution-facts/:
  solution-facts.json  everything below, machine-readable (prepare_page.py and draft_requirements.py read it)
  page-index.md        every page definition: location, sub-pages, root dashboard, own dialogs, swapped-in surfaces
  dialog-hosts.md      every dialog and swapped-in dashboard: which page families open it (shared-surface signal 1)
  navigation.md        FSLT tree with each level's guards and the navigation type that runs them (all `static`);
                       platform path (dashboard profiles) when the solution has no FSLT
  frame-chrome.md      per FSLT section: actions and effect rows present on >= 75% of its pages (frame chrome
                       and shared preludes), so a page's reading can skip them by line
  visible-text.tsv     text, tooltips, headings, captions, messages, and C# string constants -> owner and source
                       (`sai lens find` matches names only)

Usage: python build_solution_facts.py <store> --solution-repo <path> [--config <lens config>] [--workers 4] [--force]
Runs `sai lens page --json` once per page definition (the frame-chrome and host counts need every dossier).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rollover_lib as rl  # noqa: E402

FACTS_VERSION = 1
CHROME_SHARE = 0.75
FRAME_EFFECT_LISTS = ("page_load_effects", "ui_builds", "user_messages", "xperiflow_calls", "table_shapes",
                      "one_stream_effects")


def facts_dir(store: Path) -> Path:
    return store.parent / f"{store.name}.solution-facts"


def effect_key(e: dict) -> str:
    src = e.get("source") or {}
    return f"{e.get('kind')}|{src.get('path')}:{src.get('line')}"


def page_query(sai: Path, store: Path, config: Path | None, key: str) -> dict | None:
    cmd = [str(sai), "lens", "page", key, "--store", str(store), "--json"]
    if config is not None:
        cmd += ["--config", str(config)]
    code, out, _err, _secs = rl.run(cmd, timeout=600)
    if code != 0:
        return None
    record, _repaired = rl.loads_lenient(out.decode("utf-8", errors="replace"))
    return record


def fslt_numbers(src_root: Path) -> tuple[dict[str, tuple[int, int]], dict[str, int]]:
    """Inner option type -> (section, inner option) from FSLT LeftNavigationBarButton(..., s, i) arguments, and
    section definition type -> section number by pairing `XOptionDefinitionsFactory.Create` with the next
    `new YSectionDefinition(`."""
    inner: dict[str, tuple[int, int]] = {}
    factory_section: dict[str, int] = {}
    pairs: list[tuple[str, str]] = []
    button = re.compile(r"LeftNavigationBarButton\((?:[^;()]|\([^()]*\))*?,\s*(\d+)\s*,\s*(\d+)\s*(?:,|\))")
    new_inner = re.compile(r"new\s+(\w+InnerOptionDefinition)\s*\(")
    for path in src_root.rglob("*.cs"):
        try:
            text = rl.read_text(path)
        except OSError:
            continue
        if "LeftNavigationBarButton" in text:
            last = None
            events = sorted([(m.start(), "b", m) for m in button.finditer(text)] +
                            [(m.start(), "n", m) for m in new_inner.finditer(text)], key=lambda x: x[0])
            for _pos, kind, match in events:
                if kind == "b":
                    last = (int(match.group(1)), int(match.group(2)))
                elif last and match.group(1) not in inner:
                    inner[match.group(1)] = last
                    factory_section.setdefault(path.stem, last[0])
        if "OptionDefinitionsFactory.Create" in text and "SectionDefinition" in text:
            seq = re.finditer(r"(\w+OptionDefinitionsFactory)\.Create\(|new\s+(\w+SectionDefinition)\s*\(", text)
            pending = None
            for match in seq:
                if match.group(1):
                    pending = match.group(1)
                elif pending:
                    pairs.append((pending, match.group(2)))
                    pending = None
    sections: dict[str, int] = {}
    for factory, section_type in pairs:
        for stem, number in factory_section.items():
            if stem == factory or stem.replace("InnerOption", "Option") == factory:
                sections.setdefault(section_type, number)
    return inner, sections


def as_text(value) -> str:
    """Store values are strings or LensValue records ({kind, text, via})."""
    if isinstance(value, dict):
        return str(value.get("text") or "")
    return "" if value is None else str(value)


def visible_text(store_rows: dict, solution: Path) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []

    def keep(text: str | None) -> bool:
        if not text or not text.strip() or len(text) > 400 or text.lstrip().startswith(("|!", "XFBR(")):
            return False
        if re.fullmatch(r"[\w.]+", text) and "_" in text:
            return False
        return bool(re.search(r"[A-Za-z]{2}", text)) and not re.search(r"\w+\s*=\s*[^,]+,\s*\w+\s*=", text)

    def src(fact: dict) -> str:
        s = fact.get("source") or {}
        return f"{s.get('repo')}:{s.get('path')}:{s.get('line')}"

    for c in store_rows["components"]:
        for field, kind in (("text", "component_text"), ("tool_tip", "tooltip")):
            if keep(c.get(field)):
                rows.append((c[field].strip(), kind, c["name"], src(c)))
    for p in store_rows["page_definitions"]:
        if keep(p.get("name")):
            rows.append((p["name"], "page_name (tab label)", rl.short_type(p["type"]), src(p)))
        if keep(p.get("detail_page_name")):
            rows.append((p["detail_page_name"], "detail_page_name (heading)", rl.short_type(p["type"]), src(p)))
    for e in store_rows["effects"]:
        if e["kind"] == "user_message" and keep(as_text(e.get("target"))):
            rows.append((as_text(e["target"]), "user_message", rl.short_member(e.get("owner", "")), src(e)))
        elif e["kind"] == "ui_build":
            for value in [as_text(e.get("value"))] + [as_text(v) for v in (e.get("detail") or {}).values()]:
                for text in re.findall(r"toolTip:\s*([^,)]+)|^([^,:()]+)$", value):
                    t = (text[0] or text[1]).strip().strip('"')
                    if keep(t) and not t.startswith(("styleTheme", "SolutionConstants", "$")):
                        rows.append((t, "csharp_ui_build", as_text(e.get("target")), src(e)))
    for b in store_rows["action_bindings"]:
        if b.get("origin") != "csharp":
            continue
        for field, value in (b.get("detail") or {}).items():
            for t in re.findall(r"toolTip:\s*([^,)]+)", str(value)) + ([str(value)] if field == "WithDescription" else []):
                t = t.strip().strip('"')
                if keep(t) and not t.startswith(("SolutionConstants", "styleTheme")):
                    rows.append((t, f"csharp_binding {field}", b["owner"], src(b)))
    for d in store_rows["dashboards"]:
        path = solution / d["source"]["path"]
        try:
            head = rl.read_text(path)[:4000]
        except OSError:
            continue
        match = re.search(r'pageCaption="([^"]*)"', head)
        if match and keep(match.group(1)):
            rows.append((match.group(1), "pageCaption (dialog title)", d["name"], f"solution:{d['source']['path']}:{d['source']['line']}"))
    for p in store_rows["parameters"]:
        if not p.get("value_items"):
            continue
        try:
            body = rl.read_text(solution / p["source"]["path"])
        except OSError:
            continue
        match = re.search(r'displayItems="([^"]*)"', body)
        if match:
            for item in match.group(1).split(","):
                if keep(item.strip()):
                    rows.append((item.strip(), "parameter display item", p["name"], f"solution:{p['source']['path']}"))
    code, out, _err, _ = rl.run(["rg", "-n", "--no-heading", "-g", "*.cs", "-g", "*.vb", "-e",
                                 r"const\s+string\s+\w+\s*=\s*\$?@?\"", str(solution / "src")], timeout=300)
    for line in out.decode("utf-8", errors="replace").splitlines():
        match = re.match(r"(.+?):(\d+):.*const\s+string\s+(\w+)\s*=\s*\$?@?\"([^\"]*)\"", line)
        if match and keep(match.group(4)):
            rel = Path(match.group(1)).resolve().relative_to(solution.resolve()).as_posix()
            rows.append((match.group(4), "csharp_const", match.group(3), f"solution:{rel}:{match.group(2)}"))
    return sorted(set(rows), key=lambda r: (r[0].lower(), r[1], r[2]))


def guards_for(type_name: str, members: dict, effects_by_owner: dict, edges_from: dict) -> list[dict]:
    out = []
    for mid, m in members.items():
        if m.get("containing_type") != type_name or not re.search(r"NavigationRestriction", m["name"]):
            continue
        frontier = [(mid, [rl.short_member(mid)])]
        seen = set()
        while frontier:
            current, path = frontier.pop(0)
            if current in seen or len(path) > 3:
                continue
            seen.add(current)
            for e in effects_by_owner.get(current, []):
                if e["kind"] == "user_message" and (e.get("target") or {}).get("kind") == "resolved":
                    out.append({"function": rl.short_member(mid), "message": (e.get("target") or {}).get("text"),
                                "when": " and ".join(g.get("text", "") for g in e.get("guards") or [])[:300],
                                "call_path": path, "source": f"{e['source']['path']}:{e['source']['line']}"})
            for edge in edges_from.get(current, []):
                frontier.append((edge["to"], path + [rl.short_member(edge["to"])]))
        if not any(g["function"] == rl.short_member(mid) for g in out):
            out.append({"function": rl.short_member(mid), "message": None, "when": "", "call_path": [],
                        "source": f"{m['source']['path']}:{m['source']['line']}"})
    return out


def build(store: Path, solution: Path, config: Path | None, workers: int, log: list[str]) -> dict:
    began = time.perf_counter()
    rows = {name: rl.load_jsonl(store, name) for name in ("page_definitions", "components", "dashboards", "effects",
                                                         "members", "call_edges", "action_bindings", "parameters")}
    pds = {p["id"]: p for p in rows["page_definitions"]}
    parent = {child: p["id"] for p in pds.values() for child in p.get("children") or []}
    members = {m["id"]: m for m in rows["members"]}
    effects_by_owner = defaultdict(list)
    for e in rows["effects"]:
        effects_by_owner[e["owner"]].append(e)
    edges_from = defaultdict(list)
    for edge in rows["call_edges"]:
        edges_from[edge["from"]].append(edge)

    inner_numbers, section_numbers = fslt_numbers(solution / "src") if (solution / "src").exists() else ({}, {})
    has_fslt = any(p["kind"] == "page" for p in pds.values())

    def family(pid: str) -> str:
        while pid in parent and pds.get(parent[pid], {}).get("kind") == "page":
            pid = parent[pid]
        return pid

    def location(pid: str) -> dict:
        chain, cur = [], pid
        while cur in pds:
            chain.append(pds[cur])
            cur = parent.get(cur)
        loc: dict = {}
        pages = [p for p in chain if p["kind"] == "page"]
        inner = next((p for p in chain if p["kind"] == "inner_option"), None)
        if inner and rl.short_type(inner["type"]) in inner_numbers:
            loc["section"], loc["inner_option"] = inner_numbers[rl.short_type(inner["type"])]
        if inner:
            loc["inner_option_name"] = inner.get("name")
        if pages:
            top = pages[-1]
            loc["page"] = int(top["page_number"]) if str(top.get("page_number", "")).isdigit() else None
            if len(pages) > 1:
                loc["sub_page"] = int(pages[0]["page_number"]) if str(pages[0].get("page_number", "")).isdigit() else None
        return loc

    page_ids = [pid for pid, p in pds.items() if p["kind"] == "page" and not p.get("is_framework_code")]
    log.append(f"running `sai lens page --json` for {len(page_ids)} page definitions ({workers} workers)")
    sai = rl.ensure_sai(log)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        dossiers = dict(zip(page_ids, pool.map(lambda pid: page_query(sai, store, config, rl.short_type(pds[pid]["type"])), page_ids)))
    query_secs = time.perf_counter() - began

    pages: dict[str, dict] = {}
    hosts: dict[str, dict] = defaultdict(lambda: {"entry": set(), "families": set(), "pages": set(), "evidence": []})
    section_of: dict[str, str] = {}
    for pid in page_ids:
        p = pds[pid]
        d = dossiers.get(pid) or {}
        comps = d.get("components") or []
        dialogs = sorted({c["dashboard_for_dialog"] for c in comps if c.get("dashboard_for_dialog")})
        csharp_dialogs = sorted({(b.get("detail") or {}).get("WithDashboardForDialog") for b in d.get("c_sharp_bindings") or []} - {None})
        swapped = sorted({e["target"] for e in d.get("page_load_effects") or [] if e["kind"] == "navigation_override"})
        for a in d.get("actions") or []:
            for e in a.get("effects") or []:
                if e["kind"] == "navigation_override":
                    swapped.append(e["target"])
                if e["kind"] == "dialog_launch" and re.fullmatch(r"[\w]+", e.get("target") or ""):
                    dialogs.append(e["target"])
        loc = location(pid)
        chain, cur = [], pid
        while cur in parent:
            cur = parent[cur]
            chain.append(cur)
        inner = next((c for c in chain if pds[c]["kind"] == "inner_option"), None)
        section_key = f"section {loc['section']}" if "section" in loc else (inner or "no section")
        section_of[pid] = section_key
        pages[pid] = {
            "type": rl.short_type(p["type"]), "full_type": p["type"], "name": p.get("name"),
            "detail_page_name": p.get("detail_page_name"), "root_dashboard": p.get("dashboard_name"),
            "page_number": p.get("page_number"), "children": [rl.short_type(pds[c]["type"]) for c in p.get("children") or [] if c in pds],
            "parent": rl.short_type(pds[parent[pid]]["type"]) if pid in parent else None,
            "family": rl.short_type(pds[family(pid)]["type"]), "location": loc, "section_key": section_key,
            "folder": str(Path(p["source"]["path"]).parent.as_posix()), "source": f"{p['source']['path']}:{p['source']['line']}",
            "dossier_ok": bool(d), "dashboards": [x["name"] for x in d.get("dashboards") or []],
            "dialogs": sorted(set(dialogs)), "chrome_dialogs": csharp_dialogs, "swapped_in": sorted(set(swapped)),
            "actions": len(d.get("actions") or []), "c_sharp_bindings": len(d.get("c_sharp_bindings") or []),
        }
        fam = pages[pid]["family"]
        for target in set(dialogs):
            hosts[target]["entry"].add("offered"); hosts[target]["families"].add(fam); hosts[target]["pages"].add(pages[pid]["type"])
        for target in set(csharp_dialogs):
            hosts[target]["entry"].add("offered (C#-built control)"); hosts[target]["families"].add(fam); hosts[target]["pages"].add(pages[pid]["type"])
        for target in set(swapped):
            hosts[target]["entry"].add("swapped_in"); hosts[target]["families"].add(fam); hosts[target]["pages"].add(pages[pid]["type"])

    comps_by_dialog = defaultdict(list)
    dash_members = defaultdict(list)
    for dsh in rows["dashboards"]:
        for m in dsh.get("members") or []:
            dash_members[m].append(dsh["name"])
    for c in rows["components"]:
        if c.get("dashboard_for_dialog"):
            comps_by_dialog[c["dashboard_for_dialog"]].append(c)
    dash_by_name = {d["name"]: d for d in rows["dashboards"]}
    host_rows = {}
    for target, h in hosts.items():
        xml_hosts = [{"component": c["name"], "in": dash_members.get(c["name"], [])[:3], "mu": c.get("maintenance_unit"),
                      "framework_copy": c.get("is_framework_copy")} for c in comps_by_dialog.get(target, [])]
        dash = dash_by_name.get(target, {})
        host_rows[target] = {"entry": sorted(h["entry"]), "families": sorted(h["families"]), "pages": sorted(h["pages"]),
                             "xml_host_components": xml_hosts, "maintenance_unit": dash.get("maintenance_unit"),
                             "framework_copy": dash.get("is_framework_copy"),
                             "source": f"{dash['source']['path']}:{dash['source']['line']}" if dash else None}

    by_section = defaultdict(list)
    for pid, info in pages.items():
        if info["dossier_ok"] and (info["actions"] or info["c_sharp_bindings"]):
            by_section[info["section_key"]].append(pid)
    chrome = {}
    for section, pids in by_section.items():
        owners, effs = Counter(), Counter()
        for pid in pids:
            d = dossiers[pid]
            owners.update({a["binding"]["owner"] for a in d.get("actions") or []})
            keys = set()
            for name in FRAME_EFFECT_LISTS:
                keys.update(effect_key(e) for e in d.get(name) or [])
            for a in d.get("actions") or []:
                keys.update(effect_key(e) for e in a.get("effects") or [])
            effs.update(keys)
        n = len(pids)
        threshold = max(2, int(n * CHROME_SHARE + 0.999)) if n >= 3 else n + 1
        chrome[section] = {"pages": n, "threshold": threshold,
                           "action_owners": sorted(o for o, k in owners.items() if k >= threshold),
                           "effect_keys": sorted(e for e, k in effs.items() if k >= threshold)}

    navigation = []
    for pid, p in pds.items():
        if p.get("is_framework_code"):
            continue
        runs_on = {"section": "fslt_section (Type=Section)", "inner_option": "fslt_inner_option (Type=InnerOption)",
                   "page": "fslt_page (Type=Page)"}[p["kind"]]
        navigation.append({"id": pid, "kind": p["kind"], "type": rl.short_type(p["type"]), "name": p.get("name"),
                           "parent": rl.short_type(pds[parent[pid]]["type"]) if pid in parent else None,
                           "children": [rl.short_type(pds[c]["type"]) for c in p.get("children") or [] if c in pds],
                           "location": location(pid) if p["kind"] != "section" else {"section": section_numbers.get(rl.short_type(p["type"]))},
                           "runs_on": runs_on, "guards": guards_for(p["type"], members, effects_by_owner, edges_from),
                           "source": f"{p['source']['path']}:{p['source']['line']}", "status": "static"})
    legacy = []
    definition_types = {p["type"] for p in pds.values()}
    for edge in rows["call_edges"]:
        target = members.get(edge["to"], {})
        caller_type = members.get(edge["from"], {}).get("containing_type")
        if target.get("name", "").startswith("CheckNavigationRestriction") and caller_type not in definition_types:
            legacy.append({"caller": rl.short_member(edge["from"]) if edge["from"].startswith("M:") else edge["from"],
                           "callee": rl.short_member(edge["to"]), "source": f"{edge['source']['path']}:{edge['source']['line']}"})
    profiles = []
    if not has_fslt:
        for path in (solution / "project").rglob("*.xml"):
            if "Dashboard Profiles" in path.as_posix():
                text = rl.read_text(path)
                profiles.append({"profile": path.stem, "groups": re.findall(r'dashboardGroup(?:Name)?="([^"]+)"', text)[:40],
                                 "source": path.relative_to(solution).as_posix()})

    text_rows = visible_text(rows, solution)
    return {"version": FACTS_VERSION, "store": str(store), "built_seconds": round(time.perf_counter() - began, 1),
            "page_query_seconds": round(query_secs, 1), "has_fslt": has_fslt, "pages": pages,
            "pages_without_dossier": sorted(info["type"] for info in pages.values() if not info["dossier_ok"]),
            "dialog_hosts": host_rows, "frame_chrome": chrome, "navigation": navigation, "legacy_guard_calls": legacy,
            "dashboard_profiles": profiles, "visible_text_rows": len(text_rows), "_visible_text": text_rows}


def write(facts: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    text_rows = facts.pop("_visible_text")
    (out / "solution-facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    rl.write_text(out / "visible-text.tsv", "text\tkind\towner\tsource\n" + "\n".join(
        "\t".join(c.replace("\t", " ").replace("\n", " ") for c in row) for row in text_rows) + "\n")
    lines = ["# Page index", "", f"Store `{facts['store']}`. Location from FSLT `LeftNavigationBarButton` arguments and "
             "`page_number`; `static`.", "", "| Page type | Name | Heading | Location | Root | Parent | Dialogs | Swapped in |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for info in sorted(facts["pages"].values(), key=lambda i: (str(i["location"]), i["type"])):
        loc = info["location"]
        loc_text = ".".join(str(loc.get(k)) for k in ("section", "inner_option", "page", "sub_page") if loc.get(k) is not None)
        lines.append(f"| `{info['type']}` | {info['name']} | {info['detail_page_name']} | {loc_text} | `{info['root_dashboard']}` | "
                     f"{info['parent'] or ''} | {', '.join(info['dialogs'])} | {', '.join(info['swapped_in'])} |")
    rl.write_text(out / "page-index.md", "\n".join(lines) + "\n")
    lines = ["# Dialog and swapped-in surface hosts", "", "Families = distinct top-level pages (sub-pages fold into their "
             "parent). More than one family is shared-surface signal 1. C#-built controls are usually frame chrome.", "",
             "| Surface | Entry | Families | MU | Framework copy | XML host components |", "| --- | --- | ---: | --- | --- | --- |"]
    for target, h in sorted(facts["dialog_hosts"].items(), key=lambda kv: (-len(kv[1]["families"]), kv[0])):
        lines.append(f"| `{target}` | {', '.join(h['entry'])} | {len(h['families'])}: {', '.join(h['families'][:6])}"
                     f"{' ...' if len(h['families']) > 6 else ''} | {h['maintenance_unit']} | {h['framework_copy']} | "
                     f"{', '.join(x['component'] for x in h['xml_host_components'][:5])} |")
    rl.write_text(out / "dialog-hosts.md", "\n".join(lines) + "\n")
    lines = ["# Navigation (static)", "", "Each level's guards run only on the navigation type in `runs_on` (FSLT runs the guards "
             "of the level the request names). Re-verify each citation for the page you write.", ""]
    for node in sorted(facts["navigation"], key=lambda n: (n["kind"] != "section", str(n["location"]), n["type"])):
        lines.append(f"## {node['kind']} `{node['type']}` {node.get('name') or ''} {node['location']}")
        lines.append(f"- source `{node['source']}`; parent {node['parent']}; children {', '.join(node['children']) or 'none'}; runs on {node['runs_on']}")
        for g in node["guards"]:
            lines.append(f"- guard `{g['function']}`: {g['message']!r} when `{g['when']}` at `{g['source']}` via {' > '.join(g['call_path'])}")
        lines.append("")
    if facts["legacy_guard_calls"]:
        lines += ["## Callers of CheckNavigationRestriction* outside the FSLT navigation code (legacy path candidates)", ""]
        lines += [f"- {c['caller']} -> {c['callee']} at `{c['source']}`" for c in facts["legacy_guard_calls"]]
    if facts["dashboard_profiles"]:
        lines += ["", "## Dashboard profiles (platform path)", ""]
        lines += [f"- {p['profile']}: groups {', '.join(p['groups'])} (`{p['source']}`)" for p in facts["dashboard_profiles"]]
    rl.write_text(out / "navigation.md", "\n".join(lines) + "\n")
    lines = ["# Frame chrome per FSLT section", "", f"Rows present on at least {int(CHROME_SHARE * 100)}% of a section's pages: "
             "frame chrome or shared preludes. prepare_page.py uses these to mark dossier rows to skip.", ""]
    for section, c in sorted(facts["frame_chrome"].items()):
        lines += [f"## {section}: {c['pages']} pages, threshold {c['threshold']}", "",
                  f"- action owners ({len(c['action_owners'])}): " + ", ".join(f"`{o}`" for o in c["action_owners"]),
                  f"- effect rows: {len(c['effect_keys'])}", ""]
    rl.write_text(out / "frame-chrome.md", "\n".join(lines) + "\n")
    facts["_visible_text"] = text_rows


def ensure(store: Path, solution: Path, config: Path | None, log: list[str], workers: int = 4, force: bool = False) -> tuple[dict, Path, str]:
    out = facts_dir(store)
    target = out / "solution-facts.json"
    if target.exists() and not force:
        facts = json.loads(target.read_text(encoding="utf-8"))
        if facts.get("version") == FACTS_VERSION:
            log.append(f"solution facts cached ({out.name})")
            return facts, out, "cached"
    facts = build(store, solution, config, workers, log)
    temp = out.parent / f"{out.name}.building"
    write(facts, temp)
    if out.exists():
        import shutil
        shutil.rmtree(out)
    temp.rename(out)
    facts.pop("_visible_text", None)
    log.append(f"solution facts built in {facts['built_seconds']} s ({facts['page_query_seconds']} s of page queries)")
    return facts, out, f"built {facts['built_seconds']} s"


def main() -> None:
    rl.utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("store", type=Path)
    parser.add_argument("--solution-repo", type=Path, required=True)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    log: list[str] = []
    _facts, out, how = ensure(args.store, args.solution_repo, args.config, log, args.workers, args.force)
    print("\n".join(log))
    print(f"{how}: {out}")


if __name__ == "__main__":
    main()
