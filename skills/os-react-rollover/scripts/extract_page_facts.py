"""Read-only dump of Lens store facts for one page's own dashboards.

The dossier's Q1 table omits component text and tooltips, and nothing reports
how many hosts open a dialog. This reads the JSONL store directly.

Usage: python extract_page_facts.py <store dir> <root dashboard> [<root dashboard> ...]
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path


def load(store: Path, name: str) -> list[dict]:
    with open(store / f"{name}.jsonl", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    store = Path(sys.argv[1])
    roots = sys.argv[2:]
    dashboards = {d["name"]: d for d in load(store, "dashboards")}
    components = {c["name"]: c for c in load(store, "components")}
    parameters = {p["name"]: p for p in load(store, "parameters")}
    bindings = defaultdict(list)
    for b in load(store, "action_bindings"):
        bindings[b["owner"]].append(b)
    effects = load(store, "effects")

    def short(path: str) -> str:
        return path.split("/Dashboard Groups/")[-1].split("/Dashboard Components/")[-1]

    seen: set[str] = set()

    def walk(name: str, depth: int) -> None:
        if name in seen or name not in dashboards:
            return
        seen.add(name)
        d = dashboards[name]
        print(f"{'  ' * depth}DASHBOARD {name} [{d.get('layout_type')}] group={d.get('dashboard_group')} "
              f"src={short(d['source']['path'])}:{d['source']['line']}")
        for member in d.get("members", []):
            c = components.get(member)
            if c is None:
                print(f"{'  ' * depth}  - {member} (no component fact)")
                continue
            fields = {k: c.get(k) for k in ("type", "text", "tool_tip", "bound_parameter", "param_value_for_click",
                                             "ui_action", "dashboard_for_dialog", "dashboards_to_redraw",
                                             "embedded_dashboard_expr", "display_format", "adapters")}
            fields = {k: v for k, v in fields.items() if v not in (None, "", [], False)}
            print(f"{'  ' * depth}  - {member} {json.dumps(fields, ensure_ascii=False)} "
                  f"src={short(c['source']['path'])}:{c['source']['line']}")
            for b in bindings.get(member, []):
                print(f"{'  ' * depth}      binding {b['event']} {b['raw']} (line {b['source']['line']})")
            bp = c.get("bound_parameter")
            if bp and bp in parameters:
                p = parameters[bp]
                print(f"{'  ' * depth}      param {bp} type={p.get('parameter_type')} default={p.get('default_value')!r} "
                      f"items={p.get('value_items')} query={p.get('method_query')}")
            expr = c.get("embedded_dashboard_expr") or ""
            target = re.sub(r"^\|!|!\|$", "", expr)
            if expr.startswith("|!") and target in parameters:
                p = parameters[target]
                print(f"{'  ' * depth}      slot {target} default={p.get('default_value')!r} items={p.get('value_items')}")
                for value in p.get("value_items") or []:
                    walk(value, depth + 2)
                if p.get("default_value"):
                    walk(p["default_value"], depth + 2)
            elif expr:
                walk(expr, depth + 1)

    for root in roots:
        walk(root, 0)
        print()

    print("== Dialog hosts (XML dashboardForDialog, whole solution)")
    dialogs = defaultdict(list)
    for c in components.values():
        if c.get("dashboard_for_dialog"):
            dialogs[c["dashboard_for_dialog"]].append(c)
    page_dialogs = {components[m]["dashboard_for_dialog"] for m in
                    (m for d in seen for m in dashboards[d].get("members", []) if m in components)
                    if components[m].get("dashboard_for_dialog")}
    for target in sorted(page_dialogs):
        hosts = dialogs[target]
        print(f"- {target}: {len(hosts)} host component(s)")
        for h in hosts:
            hosted_in = [d for d, df in dashboards.items() if h["name"] in df.get("members", [])]
            print(f"    {h['name']} in {hosted_in} mu={h.get('maintenance_unit')} framework_copy={h.get('is_framework_copy')}")

    print("\n== C# dialog_launch effects (whole solution)")
    for e in effects:
        if e.get("kind") == "dialog_launch":
            print(f"- {e['target'].get('text')} owner={e.get('owner')} src={e['source']['path'].split('/')[-1]}:{e['source']['line']}")


if __name__ == "__main__":
    main()
