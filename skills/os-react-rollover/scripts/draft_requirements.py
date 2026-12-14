"""Draft the mechanical half of requirements.yaml (and stubs of surface-refs.yaml and nav-map-entry.yaml) from the
prepare outputs and the Lens facts. Read-only on everything except the three files it writes.

Every generated LR, layer, coverage block, surface ref, and nav entry carries `draft: true` and a statement or note
starting `TODO(draft)`. The agent writes the statements, confirms or deletes each stub, adds the LRs only source shows
(the mandatory source-only pass), and removes `draft: true`. render_and_check.py fails while any draft or placeholder
remains (and skips drafts with --partial).

Usage: python draft_requirements.py <package folder> [--run run-NN] [--force]
       python draft_requirements.py <package folder> --compare <finished requirements.yaml> [--draft <file>]
Writes requirements.yaml, surface-refs.yaml, nav-map-entry.yaml when absent; otherwise *.draft.yaml next to them.
Standard library only (the --compare mode needs PyYAML).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rollover_lib as rl  # noqa: E402

PLACEHOLDER = "TODO(draft)"
VERBS = [  # visible text or function-name word -> operation from the closed list
    (r"\b(add|new|create)\b", "create"), (r"\b(update|edit|modify|rename)\b", "edit"), (r"\bdelete|remove\b", "delete"),
    (r"\bsave\b", "edit"), (r"\bcancel|close\b", "cancel"), (r"\brefresh|reload\b", "refresh"), (r"\bexport|download\b", "export"),
    (r"\brun|execute|start|queue\b", "run"), (r"\bcopy|duplicate|clone\b", "copy"), (r"\barchive\b", "archive"),
    (r"\bimport|upload|load\b", "load"), (r"\bsearch\b", "search"), (r"\bfilter\b", "filter"), (r"\bsort\b", "sort"),
    (r"\bvalidate|check\b", "validate"), (r"\block|unlock\b", "lock"), (r"\bconfirm|ok|yes\b", "confirm"),
    (r"\bopen|view|show|details?\b", "open"), (r"\bnavigat", "navigate"), (r"\btoggle|enable|disable\b", "toggle"),
]
WRITE_CALL = re.compile(r"^(Post|Put|Patch|Delete|Create|Update|Remove|Start|Cancel|Run|Queue)", re.I)


def words(name: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"_", " ", name)).lower()


def op_for(*texts: str) -> str:
    for text in texts:
        low = words(text or "")
        for pat, op in VERBS:
            if re.search(pat, low):
                return op
    return "view"


def kebab(text: str, limit: int = 3) -> str:
    parts = re.findall(r"[a-z0-9]+", words(text))
    stop = {"the", "a", "an", "of", "for", "to", "and", "or", "is", "be", "this", "that", "you", "must", "cannot", "can", "not", "in", "on"}
    return "-".join([p for p in parts if p not in stop][:limit]) or "item"


def layer_of(src: dict) -> str:
    repo, path = src.get("repo"), src.get("path", "")
    if repo == "frameworks":
        head = path.split("/", 1)[0].lower()
        return f"adapter:{head}" if head in ("fsl", "fslt", "fdf") else "adapter:frameworks"
    if repo == "xbr":
        return "adapter:xbr"
    return "platform" if path.endswith(".xml") else "solution"


class Emitter:
    """Minimal YAML block emitter: single-quoted strings, short dicts in flow style."""

    @staticmethod
    def scalar(v) -> str:
        if v is None:
            return "null"
        if v is True or v is False:
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return str(v)
        return "'" + str(v).replace("'", "''").replace("\n", " ") + "'"

    def flow(self, d: dict) -> str | None:
        if not all(not isinstance(v, (dict, list)) or (isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v)) for v in d.values()):
            return None
        parts = []
        for k, v in d.items():
            parts.append(f"{k}: [{', '.join(self.scalar(x) for x in v)}]" if isinstance(v, list) else f"{k}: {self.scalar(v)}")
        text = "{ " + ", ".join(parts) + " }"
        return text if len(text) <= 180 else None

    def emit(self, obj, indent: int = 0) -> list[str]:
        pad = "  " * indent
        out: list[str] = []
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, dict) and v:
                    flow = self.flow(v)
                    out += [f"{pad}{k}: {flow}"] if flow else [f"{pad}{k}:"] + self.emit(v, indent + 1)
                elif isinstance(v, list) and v:
                    if all(not isinstance(x, (dict, list)) for x in v) and len(", ".join(map(str, v))) < 140:
                        out.append(f"{pad}{k}: [{', '.join(self.scalar(x) for x in v)}]")
                    else:
                        out.append(f"{pad}{k}:")
                        out += self.emit(v, indent + 1)
                elif isinstance(v, (dict, list)):
                    out.append(f"{pad}{k}: {'{}' if isinstance(v, dict) else '[]'}")
                else:
                    out.append(f"{pad}{k}: {self.scalar(v)}")
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, dict):
                    flow = self.flow(item)
                    if flow:
                        out.append(f"{pad}- {flow}")
                    else:
                        lines = self.emit(item, indent + 1)
                        out.append(f"{pad}- {lines[0].lstrip()}")
                        out += lines[1:]
                else:
                    out.append(f"{pad}- {self.scalar(item)}")
        return out


class Drafter:
    def __init__(self, package: Path, run_name: str | None) -> None:
        runs = sorted((package / "lens-runs").glob("run-*/prepare.json"))
        if run_name:
            runs = [package / "lens-runs" / run_name / "prepare.json"]
        if not runs or not runs[-1].exists():
            raise SystemExit("no lens-runs/run-NN/prepare.json; run prepare_page.py first")
        self.package = package
        self.prep = json.loads(runs[-1].read_text(encoding="utf-8"))
        self.run_dir = runs[-1].parent
        self.run_rel = self.run_dir.relative_to(package).as_posix()
        self.facts = json.loads((Path(self.prep["solution_facts"]) / "solution-facts.json").read_text(encoding="utf-8"))
        self.dossiers = {}
        for key in self.prep["primary_keys"]:
            path = self.run_dir / "json" / f"03-page-{key}.json"
            record, _repaired = rl.loads_lenient(path.read_text(encoding="utf-8")) if path.exists() else (None, 0)
            self.dossiers[key] = record or {}
        self.md_lines = {key: (self.run_dir / f"03-page-{key}.md").read_text(encoding="utf-8").splitlines() for key in self.prep["primary_keys"]}
        t = self.prep["target"]
        self.prefix = rl.slugify(t["name"] or t["type"])
        self.entity = self.prefix[:-1] if self.prefix.endswith("s") and not self.prefix.endswith("ss") else self.prefix
        self.code = re.sub(r"[^A-Z0-9]", "", (t["name"] or "PAGE").upper())[:4] or "PAGE"
        self.own = set(self.prep["own_components"]) | set(self.prep.get("own_adapters") or [])
        self.folders = self.prep["target"]["folders"]
        self.chrome = set((self.facts["frame_chrome"].get(self.prep.get("section_key") or "") or {}).get("effect_keys") or [])
        self.aliases = {"PAGE": self.folders[0].rstrip("/")} if self.folders else {}
        mu, ws = t.get("maintenance_unit"), t.get("workspace")
        if mu and ws:
            self.aliases["MU"] = f"project/Application Workspaces/Workspaces/{ws}/Maintenance Units/{mu}"
        self.aliases["RUN"] = self.run_rel
        self.lrs: list[dict] = []
        self.keys: Counter = Counter()

    def alias(self, path: str) -> str:
        for name, base in self.aliases.items():
            if name != "RUN" and path.startswith(base + "/"):
                return f"{name}/{path[len(base) + 1:]}"
        return path

    def md_ref(self, key: str, needle: str, after: str | None = None) -> str | None:
        """First dossier line containing needle; with `after`, search inside that Q3 subsection first."""
        lines = self.md_lines.get(key, [])
        start = 0
        if after:
            start = next((i for i, line in enumerate(lines) if line.startswith(f"### {after} ")), 0)
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("#")), len(lines))
            for i in range(start, end):
                if needle in lines[i]:
                    return f"RUN/03-page-{key}.md:{i + 1}"
        for i, line in enumerate(lines, 1):
            if needle in line:
                return f"RUN/03-page-{key}.md:{i}"
        return None

    def unique_key(self, base: str, kind: str, facet_hint: str) -> str:
        key = base
        if self.keys[(key, kind)]:
            parts = key.split(".")
            key = ".".join(parts[:3] + [kebab(facet_hint, 2)])
            n = 2
            while self.keys[(key, kind)]:
                key = ".".join(parts[:3] + [f"{kebab(facet_hint, 2)}-{n}"])
                n += 1
        self.keys[(key, kind)] += 1
        return key

    def add(self, kind: str, key: str, facet_hint: str, hint: str, evidence: list[dict], derived: list[dict], **extra) -> dict:
        lr = {"id": f"LR-{self.code}-{len(self.lrs) + 1}", "draft": True, "key": self.unique_key(key, kind, facet_hint), "kind": kind}
        if kind == "causes":
            lr["effect"] = extra.pop("effect", "backend")
        lr["statement"] = f"{PLACEHOLDER}: {hint}"
        lr["states"] = extra.pop("states", [])
        if extra.get("given"):
            lr["given"] = extra.pop("given")
        if extra.get("literals"):
            lr["literals"] = extra.pop("literals")
        lr["derived_from"] = [d for d in derived if d.get("ref")] or [{"type": "lens-fact", "ref": f"RUN/prepare-summary.md"}]
        lr["evidence"] = evidence
        lr["naming"] = extra.pop("naming", "structural")
        lr["confidence"] = "observed"
        lr["hidden"] = extra.pop("hidden", False)
        lr["quirk"] = False
        lr["surface"] = extra.pop("surface", "dashboard")
        lr.update({k: v for k, v in extra.items() if v not in (None, [], {})})
        self.lrs.append(lr)
        return lr

    def ev(self, src: dict, fact: str, found_by: str = "lens") -> dict:
        return {"source": "lens" if found_by == "lens" else src.get("repo", "solution"), "path": self.alias(src.get("path", "")),
                "lines": str(src.get("line")), "found_by": found_by, "fact": fact[:240], "layer": layer_of(src)}

    def build(self) -> dict:
        prep, t = self.prep, self.prep["target"]
        primary = prep["primary_keys"][0]
        comps = {c["name"]: c for d in self.dossiers.values() for c in d.get("components") or []}
        page_def = (self.dossiers[primary] or {}).get("page") or {}
        heading_src = page_def.get("source") or {"repo": "solution", "path": (t["source"] or ":").rsplit(":", 1)[0], "line": 1}

        heads = [x for x in [t.get("detail_page_name")] + [s.get("name") for s in t["sub_pages"]] if x]
        sub_heads = []
        for key in prep["primary_keys"][1:]:
            p = (self.dossiers.get(key) or {}).get("page") or {}
            if p.get("detail_page_name"):
                sub_heads.append(p["detail_page_name"])
        heading_literals = [{"text": h, "role": "title", "verbatim": True} for h in dict.fromkeys(sub_heads or heads[:1])]
        self.add("shows", f"{self.prefix}.page.view", "heading", "page heading and pane titles; which DetailPageName is the heading",
                 [self.ev(heading_src, f"page_definition detail_page_name {t.get('detail_page_name')!r}")],
                 [{"type": "lens-fact", "ref": self.md_ref(primary, "# Lens dossier")}], literals=heading_literals, naming="semantic")
        frame_id = None
        if prep.get("section_key"):
            loc = t.get("location") or {}
            frame_id = f"{t['code']}:{loc.get('section', 'x')}/frame"
            self.add("shows", f"{self.prefix}.frame.view", "frame", "the page renders inside the section frame; chrome traced in the frame package",
                     [self.ev(heading_src, f"page_definition in FSLT {prep['section_key']}")], [{"type": "constraint", "ref": "surface-refs.yaml frame"}],
                     boundary={"owned_by": frame_id, "scope": "frame"})
        if len(t["sub_pages"]) >= 2:
            lits = [{"text": s["name"], "role": "label", "verbatim": True} for s in t["sub_pages"]]
            lits += [{"text": f"{s['name']} Page", "role": "tooltip", "verbatim": True} for s in t["sub_pages"]]
            src0 = {"repo": "solution", "path": t["sub_pages"][0]["source"].rsplit(":", 1)[0], "line": t["sub_pages"][0]["source"].rsplit(":", 1)[1]}
            self.add("offers", f"{self.prefix}.sub-page.navigate", "sub-page", "sub-page buttons and what switching keeps",
                     [self.ev(src0, "page_definition children " + ", ".join(s["type"] for s in t["sub_pages"]))], [{"type": "lens-fact", "ref": self.md_ref(primary, "SubPageButton")}],
                     literals=lits, naming="semantic")
            self.add("shows", f"{self.prefix}.sub-page.load", "default", "the sub-page shown when none is chosen (FSLT: the first PageNumber)",
                     [self.ev(src0, f"page_number {t['sub_pages'][0]['page_number']}")], [{"type": "manual-read", "ref": t["sub_pages"][0]["source"]}])

        shared = {s["surface"]: s for s in prep["surfaces"] if s["shared"] == "true"}
        seen_bindings, seen_msgs, seen_calls = set(), set(), set()
        backend: dict[str, set] = {}
        for key in prep["primary_keys"]:
            dossier = self.dossiers.get(key) or {}
            for a in dossier.get("actions") or []:
                b = a["binding"]
                if b["owner"] not in self.own or b["id"] in seen_bindings:
                    continue
                seen_bindings.add(b["id"])
                comp = comps.get(b["owner"], {})
                text, tip = comp.get("text") or "", comp.get("tool_tip") or ""
                lits = [{"text": x, "role": r, "verbatim": True} for x, r in ((text, "label"), (tip, "tooltip")) if x and not x.startswith(("XFBR", "|!"))]
                ctype = comp.get("type") or b.get("owner_kind")
                ref = self.md_ref(key, f"### {b['owner']} ")
                ev = [self.ev(b["source"], f"binding {b['event']} {b['raw']}")]
                if b["event"] == "data_set" or ctype == "adapter":
                    lr = self.add("shows", f"{self.prefix}.{self.entity}.list", b["owner"], f"what {b['owner']} lists, columns, order",
                                  ev, [{"type": "lens-fact", "ref": ref}], naming="semantic")
                    shapes = [e for e in a.get("effects") or [] if e["kind"] == "table_shape" and (e.get("source") or {}).get("path", "").startswith(tuple(self.folders))]
                    if shapes:
                        lr["notes"] = f"{PLACEHOLDER}: table shaping " + "; ".join(e["target"] for e in shapes[:12])
                    continue
                if ctype in ("GridView", "TreeView", "BIViewer") or (ctype in ("ComboBox", "RadioButtonGroup", "DateSelector") and b["event"] == "selection_changed"):
                    op = "select" if ctype in ("GridView", "TreeView", "BIViewer") else "filter"
                else:
                    op = op_for(text, tip, b["owner"], b.get("function") or "")
                boundary = None
                dlg = comp.get("dashboard_for_dialog")
                if dlg in shared:
                    boundary = {"owned_by": dlg, "scope": "entry-point"}
                self.add("offers", f"{self.prefix}.{self.entity}.{op}", text or tip or b["owner"],
                         f"{ctype} {text or tip or b['owner']}: what it does ({b.get('function')} {b.get('options')}); guards; result",
                         ev, [{"type": "lens-fact", "ref": ref}], literals=lits, boundary=boundary,
                         surface="platform-chrome" if ctype == "BIViewer" else "dashboard")
                for e in a.get("effects") or []:
                    src = e.get("source") or {}
                    ekey = f"{e['kind']}|{src.get('path')}:{src.get('line')}"
                    if ekey in self.chrome:
                        continue
                    if e["kind"] == "user_message" and (e["target"], src.get("path"), src.get("line")) not in seen_msgs:
                        seen_msgs.add((e["target"], src.get("path"), src.get("line")))
                        via = (e.get("detail") or {}).get("via", "")
                        runtime = e["target"].startswith(("{runtime", "{param", "{"))
                        kind = "shows" if "ShowMessage" in via and "throw" not in via else "enforces"
                        facet = "success" if kind == "shows" else kebab(e["target"] if not runtime else e.get("from") or "message", 2)
                        cond = re.sub(r"^when\s+", "", e.get("condition", ""))
                        self.add(kind, f"{self.prefix}.{self.entity}.{op}.{facet}", e["target"],
                                 (f"runtime message on {b['owner']} (read the callee's constant returns) when {cond[:200]}" if runtime
                                  else f"message on {b['owner']} when {cond[:200]}"),
                                 [self.ev(src, f"user_message {e['target'][:150]!r} via {via}")],
                                 [{"type": "lens-fact", "ref": self.md_ref(key, e['target'][:60], b["owner"])}],
                                 literals=[] if runtime else [{"text": e["target"], "role": "message", "verbatim": True}],
                                 notes=f"{PLACEHOLDER}: condition {cond[:300]}; from {e.get('from')}")
                    elif e["kind"] in ("xperiflow_call", "job_post", "onestream_db", "dm_sequence"):
                        backend.setdefault(e["target"], set())
                        writes = (e["kind"] in ("job_post", "dm_sequence")
                                  or (e["kind"] == "xperiflow_call" and WRITE_CALL.match(e["target"]))
                                  or (e["kind"] == "onestream_db" and re.search(r"sql:(INSERT|UPDATE|DELETE|MERGE)|Save\w*Table", e["target"], re.I)))
                        if writes and (e["target"], b["owner"]) not in seen_calls:
                            seen_calls.add((e["target"], b["owner"]))
                            lr = self.add("causes", f"{self.prefix}.{self.entity}.{op}", e["target"],
                                          f"{e['kind']} {e['target']} from {b['owner']}: what changes, visible pair",
                                          [self.ev(src, f"{e['kind']} {e['target']}")], [{"type": "lens-fact", "ref": self.md_ref(key, e['target'], b["owner"])}],
                                          hidden=True, notes=f"{PLACEHOLDER}: visible pair LR id, or no visible pair")
                            backend[e["target"]].add(lr["id"])
            for e in dossier.get("page_load_effects") or []:
                src = e.get("source") or {}
                if f"{e['kind']}|{src.get('path')}:{src.get('line')}" in self.chrome:
                    continue
                if e["kind"] == "navigation_override" and ("nav", e["target"]) not in seen_calls:
                    seen_calls.add(("nav", e["target"]))
                    boundary = {"owned_by": e["target"], "scope": "entry-point"} if e["target"] in shared else None
                    self.add("enforces", f"{self.prefix}.page.lock", e["target"], f"page load swaps in {e['target']} when {e.get('condition', '')[:160]}",
                             [self.ev(src, f"navigation_override {e['target']} {e.get('condition', '')[:120]}")],
                             [{"type": "lens-fact", "ref": self.md_ref(key, 'navigation_override')}], boundary=boundary)
                elif e["kind"] == "user_message" and e["target"] not in seen_msgs and src.get("path", "").startswith(tuple(self.folders)):
                    seen_msgs.add(e["target"])
                    self.add("handles", f"{self.prefix}.page.error", e["target"], f"page-load message when {e.get('condition', '')[:160]}",
                             [self.ev(src, f"user_message {e['target'][:150]!r}")], [{"type": "lens-fact", "ref": self.md_ref(key, e['target'][:60])}],
                             literals=[{"text": e["target"], "role": "message", "verbatim": True}])
                elif e["kind"] == "xperiflow_call":
                    backend.setdefault(e["target"], set())

        captions = {}
        tsv = Path(prep["solution_facts"]) / "visible-text.tsv"
        if tsv.exists():
            for row in tsv.read_text(encoding="utf-8").splitlines()[1:]:
                cols = row.split("\t")
                if len(cols) == 4 and cols[1].startswith("pageCaption"):
                    captions[cols[2]] = (cols[0], cols[3])
        dash_by_name = {d["name"]: d for dsr in self.dossiers.values() for d in dsr.get("dashboards") or []}
        dialog_targets = sorted({c.get("dashboard_for_dialog") for c in comps.values() if c["name"] in self.own} - {None} - set(shared))
        for dlg in dialog_targets:
            members, stack, seen_d = [], [dlg], set()
            while stack:
                name = stack.pop()
                if name in seen_d or name not in dash_by_name:
                    continue
                seen_d.add(name)
                for m in dash_by_name[name].get("members") or []:
                    c = comps.get(m) or {}
                    if c.get("embedded_dashboard_expr") and not c["embedded_dashboard_expr"].startswith("|!"):
                        stack.append(c["embedded_dashboard_expr"])
                    elif c.get("type") in ("Label", "TextBox", "ComboBox", "Button", "GridView") and (c.get("text") or c.get("tool_tip")):
                        members.append(c)
            caption, csrc = captions.get(dlg, (None, None))
            lits = ([{"text": caption, "role": "title", "verbatim": True}] if caption else []) + [
                {"text": c.get("text") or c.get("tool_tip"), "role": "label", "verbatim": True}
                for c in members if not str(c.get("text") or "").startswith(("XFBR", "|!"))][:12]
            src = (dash_by_name[dlg].get("source") if dlg in dash_by_name else None) or {"repo": "solution", "path": "", "line": 1}
            self.add("shows", f"{self.prefix}.{self.entity}.open", kebab(re.sub(r"^dlg_|_0_Frame_\w+$", "", dlg), 2),
                     f"what dialog {dlg} shows: title, fields, buttons, pre-filled values",
                     [self.ev(src, f"dashboard {dlg} pageCaption {caption!r}")], [{"type": "lens-fact", "ref": self.md_ref(primary, dlg)}],
                     literals=lits, naming="semantic", states=[])

        for surface, s in shared.items():
            if s["entry"] == "offered" and not any((lr.get("boundary") or {}).get("owned_by") == surface for lr in self.lrs):
                self.add("offers", f"{self.prefix}.{kebab(surface, 2)}.open", surface, f"how the page opens shared surface {surface}",
                         [{"source": "lens", "path": self.alias((s.get("source") or ":").rsplit(":", 1)[0]), "lines": (s.get("source") or ":1").rsplit(":", 1)[1],
                           "found_by": "lens", "fact": f"surface {surface} hosts {s['other_hosts'][:4]}", "layer": "platform"}],
                         [{"type": "lens-fact", "ref": f"RUN/prepare-summary.md"}], boundary={"owned_by": surface, "scope": "entry-point"})

        states = [{"id": "dialog/" + kebab(re.sub(r"^dlg_|_0_Frame_\w+$", "", d), 3), "condition": f"{PLACEHOLDER}: {d} open", "draft": True}
                  for d in sorted(x for x in prep["own_dashboards"] if x in {c.get("dashboard_for_dialog") for c in comps.values()})]
        own_slots = set(prep.get("own_slots") or []) | {"(navigation_override)"}
        seen_values = set()
        for key in prep["primary_keys"]:
            vs = (self.dossiers.get(key) or {}).get("view_states") or {}
            for st in vs.get("states") or []:
                for slot, value in (st.get("slots") or {}).items():
                    if slot in own_slots and (slot, value) not in seen_values:
                        seen_values.add((slot, value))
                        states.append({"id": f"state-{kebab(value, 4)}", "draft": True,
                                       "condition": f"{PLACEHOLDER}: rename by the visible condition; slot {slot} = {value} ({key} view states)"})
        given = []
        for n in prep["navigation_chain"]:
            for g in n["guards"]:
                if g.get("message"):
                    given.append({"id": kebab(g["message"], 4), "text": f"{PLACEHOLDER}: the condition behind {g['message'][:120]!r} ({g['function']}, runs on {n['runs_on']})",
                                  "draft": True})
        given = list({g["id"]: g for g in given}.values())

        own_holes = [h for c in prep["coverage"] for h in c.get("own_holes") or []
                     if not h.startswith("write_value_runtime") and "resolved per view state" not in h]
        unknowns = []
        for i, h in enumerate(dict.fromkeys(own_holes), 1):
            reason = h.split(":", 1)[0]
            unknowns.append({"id": f"U-{i}", "draft": True, "question": f"{PLACEHOLDER}: {h.split(':', 1)[1].strip()[:260]}",
                             "reason": reason, "affects": [], "source": "lens coverage", "status": "open"})

        interactive = sorted(c for c in self.own if (comps.get(c) or {}).get("type") in
                             ("Button", "ComboBox", "GridView", "TextBox", "BIViewer", "RadioButtonGroup", "DateSelector", "SqlTableEditor", "TreeView"))
        handlers = sorted({e.get("from") for d in self.dossiers.values() for a in d.get("actions") or [] if a["binding"]["owner"] in self.own
                           for e in a.get("effects") or [] if (e.get("source") or {}).get("path", "").startswith(tuple(self.folders))} - {None})
        bos = [{"id": f"BO-{i}", "operation": op, "used_by": sorted(ids)} for i, (op, ids) in enumerate(sorted(backend.items()), 1)]
        vs_count = len(((self.dossiers.get(primary) or {}).get("view_states") or {}).get("states") or [])
        coverage = {"counted_by": "hand", "draft": True,
                    "note": f"{PLACEHOLDER}: page-scoped hand count; prepare seeded these from own components and actions",
                    "view_states": {"count": vs_count, "mapped": 0},
                    "interactive_elements": {"count": len(interactive), "mapped": 0, "items": f"{PLACEHOLDER}: " + ", ".join(interactive)},
                    "handlers_reached": {"count": len(handlers), "mapped": 0, "items": f"{PLACEHOLDER}: " + "; ".join(handlers)},
                    "backend_operations": bos,
                    "platform_side_effects": {"count": prep["scan_counts"].get("session state", 0), "mapped": 0,
                                              "items": f"{PLACEHOLDER}: session and BRApi writes from 09-source-scan.txt"},
                    "shared_surfaces_referenced": {"count": len(shared), "note": "referenced, not traced"},
                    "uncovered": []}

        sources = []
        for role, st in prep["sources"].items():
            sources.append({"name": role, "repo": repo_name(st["path"]), "commit": st["commit"], "dirty": st["dirty"], "path": st["path"].replace("\\", "/")})
        manifest = json.loads((self.run_dir / "00-manifest.json").read_text(encoding="utf-8"))
        sources.append({"name": "lens", "schema": manifest.get("schema_version"), "tool_commit": prep["lens_tool"]["commit"][:12],
                        "tool_branch": prep["lens_tool"]["branch"], "store": prep["store"].replace("\\", "/"), "run": self.run_rel})
        layers = {"platform": "applied", "adapters": [{"name": x["name"], "applied": x["applied"], "evidence": x["evidence"],
                                                       **({"scope": x["scope"]} if x.get("scope") else {}), "draft": True} for x in prep["layers"]],
                  "code_language": prep["code_language"], "handler_home": f"{PLACEHOLDER}: services {', '.join(prep['handler_services'])}",
                  "solution_notes": "none"}
        page = {"id": t["page_id"], "name": t["name"], "key_prefix": self.prefix}
        if t["sub_pages"]:
            page["sub_pages"] = [{"id": s["id"], "name": s["name"], **({"default": True} if s.get("default") else {})} for s in t["sub_pages"]]
        doc = {"schema": "legacy-requirements/v0", "page": page, "written_blind_to_mock": True, "sources": sources,
               "path_aliases": self.aliases, "baseline": None, "layers": layers, "state_vocabulary": states,
               "given_vocabulary": given, "coverage": coverage,
               "constraints": [{"id": "CN-1", "tag": "provenance", "text": "Written blind to the target mock from " + ", ".join(
                   f"{s['repo']} {s['commit'][:9]}" for s in sources if s.get("commit")) + f", Lens {self.run_rel}."}],
               "unknowns": unknowns, "requirements": self.lrs}
        refs = self.surface_refs(shared, comps, frame_id)
        nav = self.nav_entry()
        return {"requirements": doc, "surface-refs": refs, "nav-map-entry": nav}

    def surface_refs(self, shared: dict, comps: dict, frame_id: str | None) -> dict:
        t = self.prep["target"]
        refs = {"schema": "surface-refs/v0", "host": t["page_id"]}
        frame_lr = next((lr["id"] for lr in self.lrs if (lr.get("boundary") or {}).get("scope") == "frame"), None)
        if frame_id:
            refs["frame"] = {"package": frame_id, "path": "not built", "draft": True,
                             "host_configuration": [{"name": "DetailPageName", "value": t.get("detail_page_name"), "source": [t["source"]]}],
                             "host_lr": frame_lr, "evidence": [t["source"]]}
        refs["surface_refs"] = []
        for surface, s in shared.items():
            opener = next((c for c in comps.values() if c.get("dashboard_for_dialog") == surface and c["name"] in self.own), None)
            host = next((lr["id"] for lr in self.lrs if (lr.get("boundary") or {}).get("owned_by") == surface), None)
            refs["surface_refs"].append({
                "surface": surface, "draft": True, "entry": s["entry"], "shared": True, "signals": [int(x) for x in s["signals"]],
                "signal_evidence": f"solution facts dialog-hosts: other host families {', '.join(s['other_hosts'][:6])}",
                "opened_by": {"component": {"kind": (opener or {}).get("type"), "label": (opener or {}).get("text"), "tooltip": (opener or {}).get("tool_tip")},
                              "summary": f"{PLACEHOLDER}: how the page opens or swaps it in"} if opener else {"summary": f"{PLACEHOLDER}: swapped in by the page (see its LR)"},
                "display": {"kind": "dialog" if opener else "embedded_swap", "ui_action": (opener or {}).get("ui_action")},
                "inputs": {"parameters_from_host": f"{PLACEHOLDER}", "session_state": f"{PLACEHOLDER}"},
                "guards": [], "after_close": {"host_action": f"{PLACEHOLDER}", "result_to_host": f"{PLACEHOLDER}"},
                "host_lr": host, "dossier": "none yet", "evidence": [s.get("source")], "confidence": "static"})
        return refs

    def nav_entry(self) -> dict:
        t, prep = self.prep["target"], self.prep
        pre, guards = [], []
        for n in prep["navigation_chain"]:
            for g in n["guards"]:
                cid = "C-" + kebab(g.get("message") or g["function"], 4)
                if g.get("message") and cid not in {p["id"] for p in pre}:
                    pre.append({"id": cid, "kind": "state", "failure": "blocked", "message": g["message"], "source": g["source"], "status": "static", "draft": True})
                guards.append({"id": cid, "runs_on": n["runs_on"].split(" ")[0], "function": g["function"], "source": g["source"]})
        hierarchy = [{"level": n["kind"], "name": n.get("name") or n["type"]} for n in reversed(prep["navigation_chain"])]
        return {"schema": "nav-map/v0",
                "solution": {"code": t["code"], "workspace": t.get("workspace"),
                             "sources": [{"repo": repo_name(s["path"]), "commit": s["commit"][:9]} for r, s in prep["sources"].items() if r == "solution"]},
                **({"profiles": ["fslt"]} if prep.get("section_key") else {}),
                "entry_points": [{"id": "E-oneplace", "kind": "oneplace_dashboard", "steps": f"{PLACEHOLDER}"}],
                "preconditions": pre,
                "pages": [{"id": t["page_id"], "draft": True, "page": {"id": t["page_id"], "name": t["name"]}, "hierarchy": hierarchy,
                           "location": {"framework": "fslt", **t.get("location", {})} if prep.get("section_key") else {},
                           "root_dashboard": t["root_dashboards"][0] if t["root_dashboards"] else None,
                           "requires": [p["id"] for p in pre],
                           "paths": [{"id": "primary", "from": "E-oneplace", "steps": f"{PLACEHOLDER}: steps from navigation.md"}],
                           "guards": guards, "status": "static"}]}


def repo_name(path: str) -> str:
    p = Path(path)
    return p.parent.name.replace("-worktrees", "") if p.parent.name.endswith("-worktrees") else p.name


def write_outputs(package: Path, docs: dict, force: bool) -> list[str]:
    em = Emitter()
    written = []
    header = {"requirements": "# Legacy requirements (DRAFT, os-react-rollover stage 1). Generated by scripts/draft_requirements.py;\n"
                              "# fill every TODO(draft), confirm or delete each stub, add the source-only LRs, then remove draft: true.\n",
              "surface-refs": "# Surface references (stub from draft_requirements.py); fill TODO(draft) and remove draft: true.\n",
              "nav-map-entry": "# Navigation entry (stub from draft_requirements.py); every fact static until replayed.\n"}
    for name, doc in docs.items():
        target = package / f"{name}.yaml"
        if target.exists() and not force:
            target = package / f"{name}.draft.yaml"
        rl.write_text(target, header[name] + "\n".join(em.emit(doc)) + "\n")
        written.append(target.name)
    return written


def load_yaml(path: Path) -> dict:
    try:
        import yaml
    except ImportError:
        sys.path.insert(0, str(Path(__import__("os").environ.get("TEMP", "")) / "pyyaml-rollover"))
        import yaml
    return yaml.safe_load(rl.read_text(path)) or {}


def intervals(text: str) -> list[tuple[int, int]]:
    out = []
    for part in re.split(r"\s*,\s*", text.strip()):
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part) or re.fullmatch(r"(\d+)", part)
        if m:
            out.append((int(m.group(1)), int(m.group(m.lastindex))))
    return out


def evidence_points(doc: dict, primary_dossier: set[str]) -> dict[str, set[tuple[str, int, int]]]:
    """LR id -> {(file, lo, hi)} from evidence and derived_from refs. The primary dossier is renamed `dossier` so a
    run that named it differently (03-page-library-subpage.md) still matches by line."""
    out = {}

    def name_of(path: str) -> str:
        name = Path(path).name.lower()
        return "dossier" if name in primary_dossier else name

    for lr in doc.get("requirements") or []:
        pts = set()
        for ev in lr.get("evidence") or []:
            for lo, hi in intervals(str(ev.get("lines") or "")) if ev.get("lines") is not None else []:
                pts.add((name_of(str(ev.get("path") or "")), lo, hi))
        for d in lr.get("derived_from") or []:
            for ref in re.split(r";\s*", str(d.get("ref") or "")):
                m = re.match(r"(.+?):([\d,\s\-]+)", ref.strip())
                if m:
                    for lo, hi in intervals(m.group(2)):
                        pts.add((name_of(m.group(1)), lo, hi))
        out[lr.get("id")] = pts
    return out


def compare(draft: dict, final: dict, primary_dossier: set[str], chrome_ranges: list[tuple[int, int]] | None = None) -> dict:
    dpts, fpts = evidence_points(draft, primary_dossier), evidence_points(final, primary_dossier)
    d_lrs, f_lrs = draft.get("requirements") or [], final.get("requirements") or []

    def near(a: tuple[str, int, int], b: tuple[str, int, int]) -> bool:
        return a[0] == b[0] and a[1] - 3 <= b[2] and b[1] - 3 <= a[2]

    def frame_like(lr: dict) -> bool:
        bnd = lr.get("boundary") or {}
        return bnd.get("scope") == "frame" or bool(re.search(r"\.(chrome|frame)\.", str(lr.get("key"))))

    def lits(lr):
        return {str(x.get("text", "")).strip().lower() for x in lr.get("literals") or [] if len(str(x.get("text", ""))) >= 4}

    def tail(lr):
        return ".".join(str(lr.get("key", "")).split(".")[1:3])

    matches: dict[str, list[tuple[str, str]]] = {f["id"]: [] for f in f_lrs}
    for d in d_lrs:
        for f in f_lrs:
            how = None
            if any(near(a, b) for a in dpts[d["id"]] for b in fpts[f["id"]]):
                how = "evidence"
            elif lits(d) & lits(f) and d.get("kind") == f.get("kind"):
                how = "literal"
            elif tail(d) == tail(f) and d.get("kind") == f.get("kind"):
                how = "key"
            elif frame_like(d) and frame_like(f) and d.get("kind") == f.get("kind"):
                how = "frame"
            if how:
                matches[f["id"]].append((d["id"], how))
    used = {d for v in matches.values() for d, _ in v}
    covered = [f for f, v in matches.items() if v]
    order = ["evidence", "literal", "key", "frame"]
    by_how = Counter(min((h for _d, h in v), key=order.index) for v in matches.values() if v)
    kinds_total = Counter(f.get("kind") for f in f_lrs)
    kinds_cov = Counter(f.get("kind") for f in f_lrs if matches[f["id"]])

    def in_chrome(f: dict) -> bool:
        pts = [p for p in fpts[f["id"]] if p[0] == "dossier"]
        return bool(pts) and bool(chrome_ranges) and all(any(lo <= p[1] and p[2] <= hi for lo, hi in chrome_ranges) for p in pts)

    uncovered = [f for f in f_lrs if not matches[f["id"]]]
    return {"final_lrs": len(f_lrs), "stubs": len(d_lrs), "final_covered": len(covered), "by_match": dict(by_how),
            "by_kind": {k: f"{kinds_cov[k]}/{n}" for k, n in sorted(kinds_total.items())},
            "uncovered_in_frame_chrome": [f"{f['id']} {f.get('kind')} {f.get('key')}" for f in uncovered if in_chrome(f)],
            "uncovered": [f"{f['id']} {f.get('kind')} {f.get('key')}" for f in uncovered if not in_chrome(f)],
            "spurious": [f"{d['id']} {d.get('kind')} {d.get('key')} :: {str(d.get('statement'))[len(PLACEHOLDER) + 2:][:90]}" for d in d_lrs if d["id"] not in used]}


def main() -> None:
    rl.utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path)
    parser.add_argument("--run")
    parser.add_argument("--force", action="store_true", help="overwrite requirements.yaml and the two stubs")
    parser.add_argument("--compare", type=Path, help="finished requirements.yaml to measure stub coverage against")
    parser.add_argument("--draft", type=Path, help="draft to compare (default: the package's requirements[.draft].yaml)")
    parser.add_argument("--final-dossier", action="append", default=[],
                        help="file name the finished run used for the same primary dossier (repeat)")
    args = parser.parse_args()
    if args.compare:
        draft_path = args.draft or next(p for p in (args.package / "requirements.draft.yaml", args.package / "requirements.yaml") if p.exists())
        prep_path = sorted((args.package / "lens-runs").glob("run-*/prepare.json"))[-1]
        prep = json.loads(prep_path.read_text(encoding="utf-8"))
        primary = prep["dossier_index"][0]
        chrome_ranges = [(s["start"], s["end"]) for s in primary["sections"] if s.get("class") == "chrome"]
        chrome_ranges += [tuple(r) for s in primary["sections"] for r in s.get("chrome_ranges") or []]
        names = {primary["file"].lower()} | {n.lower() for n in args.final_dossier}
        result = compare(load_yaml(draft_path), load_yaml(args.compare), names, chrome_ranges)
        print(json.dumps(result, indent=1))
        return
    drafter = Drafter(args.package, args.run)
    docs = drafter.build()
    written = write_outputs(args.package, docs, args.force)
    lrs = docs["requirements"]["requirements"]
    print(f"draft: {len(lrs)} LR stubs ({dict(Counter(lr['kind'] for lr in lrs))}), "
          f"{len(docs['requirements']['unknowns'])} unknown stubs, {len(docs['surface-refs']['surface_refs'])} surface refs -> {', '.join(written)}")


if __name__ == "__main__":
    main()
