#!/usr/bin/env python3
"""Resolve kyber's config for a run, and write ~/.kyber/config.json for /kyber setup.

Usage:
  kyber_config.py resolve [--available FILE] [--format text|json]
  kyber_config.py setup [--checkins LEVEL] [--budget SIZE] [--handle NAME|none]
                        [--layers PATH[,PATH...]|none] [--records PATH|none]
                        [--role 'ROLE=SLUG[,SLUG...]'] [--available FILE] [--dry-run]

`resolve` merges config/defaults.json, each team layer's config overlay, and
~/.kyber/config.json (objects merge key by key, everything else replaces; the
first listed layer wins over later ones, and you win over every layer),
validates the result against config/schema.json, applies models.budget and
models.blocked to the roles, fills the slots, and finds the extension skill
that wins for each base skill. `--format text` prints the block the router
passes into every run.

Layers are listed in the `layers` key: each entry is a folder holding
kyber-layer.json, or a repo whose kyber/ folder holds it. A layer's `skills`
list declares skills it brings (each entry a skill folder or a folder of
them); they count as base skills, so they can be disabled and extended.
Extensions are found in ~/.kyber/extensions/ (personal), then each layer's
extensions folder in order, then this plugin's extensions/base/. A broken
layer is skipped with a warning; it never stops a run.

`setup` folds the given answers into ~/.kyber/config.json, validates the merged
config, and writes only the keys that differ from the defaults.

--available names a file of model slugs this session can pass to Task, one per
line or whitespace separated ("-" reads stdin). With it, every resolved slug is
checked; without it, slugs are checked for shape only.

Standard library only, so it runs wherever the plugin is installed. Set
KYBER_HOME to use another folder than ~/.kyber.
"""

from __future__ import annotations

import argparse
import copy
import fnmatch
import json
import os
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
POINTER = SKILL_DIR / ".plugin-root"


def find_plugin_root() -> Path:
    """The Kyber clone: two folders above this skill, or the folder `.plugin-root` names.

    scripts/install-skills copies the skills into ~/.cursor/skills for setups
    where plugins are off. There the skill folder no longer sits in the clone,
    so the installer writes the clone's path into `.plugin-root` next to
    SKILL.md.
    """
    if not POINTER.is_file():
        return SKILL_DIR.parents[1]
    root = Path(POINTER.read_text(encoding="utf-8-sig").strip()).expanduser()
    if not (root / ".cursor-plugin" / "plugin.json").is_file():
        sys.exit(f"kyber: {POINTER} names {root}, which isn't a Kyber clone; rerun scripts/install-skills.ps1 (or .sh) from the clone")
    return root


PLUGIN_ROOT = find_plugin_root()
CHECKPOINTS = ("requirements", "design", "spec", "build", "verify", "pr")
STOPS = {
    "heavy": list(CHECKPOINTS),
    "moderate": ["requirements", "spec", "pr"],
    "none": [],
}
EFFORTS = ("low", "medium", "high", "xhigh")
BUDGET_STEPS = {"large": 0, "medium": 1, "small": 2}
PARENT_ALIASES = ("inherit-parent", "auto")
FALLBACK = "inherit-parent"
BASE = "base"
PERSONAL = "personal"
SLOTS = ("ui-proof", "ticket-tracker", "ticket-batch", "docs-layout", "branch-naming")
LAYER_FILE = "kyber-layer.json"
LAYER_DIR = "kyber"
VERSION_TERM = re.compile(r"(>=|<=|>|<|=)(\d+)\.(\d+)\.(\d+)")


class ConfigError(Exception):
    pass


def kyber_home() -> Path:
    return Path(os.environ.get("KYBER_HOME") or Path.home() / ".kyber")


def load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    return data


def merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def minimal(config: dict, defaults: dict) -> dict:
    """The keys of config that differ from defaults; schemaVersion is always kept."""
    out: dict = {"schemaVersion": config["schemaVersion"]} if "schemaVersion" in config else {}
    for key, value in config.items():
        if key == "schemaVersion":
            continue
        default = defaults.get(key)
        if isinstance(value, dict) and isinstance(default, dict):
            sub = minimal(value, default)
            if sub:
                out[key] = sub
        elif value != default or key not in defaults:
            out[key] = value
    return out


# A JSON Schema subset: the keywords config/schema.json uses.
JSON_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
}


def validate(value: object, schema: dict, root: dict, where: str = "config") -> list[str]:
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/"):
            raise ConfigError(f"schema $ref {ref!r} is not local")
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        return validate(value, target, root, where)
    errors: list[str] = []
    if "not" in schema and not validate(value, schema["not"], root, where):
        return [f"{where} {value!r} is not allowed"]
    if "const" in schema and value != schema["const"]:
        return [f"{where} must be {schema['const']!r}, got {value!r}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where} must be one of {', '.join(map(str, schema['enum']))}, got {value!r}"]
    kind = schema.get("type")
    if kind and not isinstance(value, JSON_TYPES[kind]):
        return [f"{where} must be a {kind}, got {value!r}"]
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}.{key} is required")
        for key, sub in value.items():
            if key in props:
                errors += validate(sub, props[key], root, f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                errors.append(f"{where}.{key} is not a known key")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{where} needs at least {schema['minItems']} entries")
        if schema.get("uniqueItems") and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            errors.append(f"{where} has duplicate entries")
        if "items" in schema:
            for i, item in enumerate(value):
                errors += validate(item, schema["items"], root, f"{where}[{i}]")
    if isinstance(value, dict) and len(value) < schema.get("minProperties", 0):
        errors.append(f"{where} needs at least {schema['minProperties']} keys")
    if isinstance(value, str) and len(value) < schema.get("minLength", 0):
        errors.append(f"{where} must not be empty")
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        errors.append(f"{where} {value!r} does not match {schema['pattern']}")
    return errors


def effort_index(parts: list[str]) -> int | None:
    """Index of the effort token: the last token, or the one before a trailing `fast`."""
    i = len(parts) - 2 if parts and parts[-1] == "fast" else len(parts) - 1
    return i if i >= 0 and (parts[i] in EFFORTS or parts[i] == "max") else None


def with_effort(slug: str, effort: str) -> str:
    parts = slug.split("-")
    i = effort_index(parts)
    if i is None:
        return slug
    parts[i] = effort
    return "-".join(parts)


def shift(slug: str, steps: int) -> str:
    """Lower a slug's effort by `steps` on low < medium < high < xhigh; nothing runs above xhigh."""
    parts = slug.split("-")
    i = effort_index(parts)
    if i is None:
        return slug
    level = EFFORTS.index(parts[i]) if parts[i] in EFFORTS else len(EFFORTS) - 1
    return with_effort(slug, EFFORTS[max(0, level - steps)])


def snap(slug: str, available: set[str] | None) -> tuple[str, bool]:
    """The slug, or its highest available effort at or below it; False when none is available."""
    if available is None or slug in PARENT_ALIASES or slug in available:
        return slug, True
    parts = slug.split("-")
    i = effort_index(parts)
    if i is not None and parts[i] in EFFORTS:
        for effort in reversed(EFFORTS[: EFFORTS.index(parts[i])]):
            candidate = with_effort(slug, effort)
            if candidate in available:
                return candidate, True
    return slug, False


def resolve_roles(
    roles: dict, user_roles: dict, budget: str, blocked: list[str], available: set[str] | None
) -> tuple[dict, dict, list[str]]:
    resolved: dict = {}
    sources: dict = {}
    warnings: list[str] = []
    steps = BUDGET_STEPS.get(budget, 0)
    for role, value in roles.items():
        from_user = role in user_roles
        sources[role] = "user" if from_user else "default"
        entries = value if isinstance(value, list) else [value]
        out: list[str] = []
        for slug in entries:
            if slug in PARENT_ALIASES:
                out.append(slug)
                continue
            target = slug if from_user else shift(slug, steps)
            final, ok = snap(target, available)
            if not ok:
                warnings.append(f"role {role!r}: {target} is not an available model; pick another or use inherit-parent")
            if any(fnmatch.fnmatchcase(final, pattern) for pattern in blocked):
                warnings.append(f"role {role!r}: {final} is blocked by models.blocked; dropped")
                continue
            out.append(final)
        if isinstance(value, list):
            resolved[role] = out or [FALLBACK]
        else:
            resolved[role] = out[0] if out else FALLBACK
    return resolved, sources, warnings


def expand(path: str, relative_to: Path) -> Path:
    p = Path(path).expanduser()
    return Path(os.path.normpath(p if p.is_absolute() else relative_to / p))


def version_tuple(text: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in match.groups()) if match else None  # type: ignore[return-value]


def in_range(version: tuple[int, int, int], spec: str) -> bool:
    ops = {
        ">=": lambda a, b: a >= b,
        "<=": lambda a, b: a <= b,
        ">": lambda a, b: a > b,
        "<": lambda a, b: a < b,
        "=": lambda a, b: a == b,
    }
    for term in spec.split():
        match = VERSION_TERM.fullmatch(term)
        if match and not ops[match.group(1)](version, tuple(int(x) for x in match.groups()[1:])):
            return False
    return True


def plugin_version(root: Path) -> str | None:
    try:
        return json.loads((root / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return None


def layer_root(path: Path) -> Path | None:
    """The folder holding kyber-layer.json: the path itself, or its kyber/ folder (a repo hosting a layer)."""
    for candidate in (path, path / LAYER_DIR):
        if (candidate / LAYER_FILE).is_file():
            return candidate
    return None


def load_layers(root: Path, home: Path, entries: list[str], schema: dict) -> tuple[list[dict], list[str]]:
    """Each configured layer that loads cleanly, in order, and a warning for each one skipped."""
    layer_schema = load_json(root / "config" / "layer.schema.json")
    version = version_tuple(plugin_version(root) or "")
    layers: list[dict] = []
    warnings: list[str] = []
    for entry in entries:
        found = layer_root(expand(entry, home))
        if found is None:
            warnings.append(f"layers entry {entry!r} has no {LAYER_FILE} (or {LAYER_DIR}/{LAYER_FILE}); skipped")
            continue
        try:
            manifest = load_json(found / LAYER_FILE)
        except ConfigError as exc:
            warnings.append(f"layer at {found}: {exc}; skipped")
            continue
        name = manifest.get("name", entry)
        errors = validate(manifest, layer_schema, layer_schema, f"{LAYER_FILE} of {name}")
        for key, value in manifest.get("config", {}).items() if isinstance(manifest.get("config"), dict) else []:
            if key in schema["properties"]:
                errors += validate(value, schema["properties"][key], schema, f"{name}.config.{key}")
        for slot, fill in manifest.get("slots", {}).items() if isinstance(manifest.get("slots"), dict) else []:
            errors += validate(fill, schema["$defs"]["slotFill"], schema, f"{name}.slots.{slot}")
        if errors:
            warnings.append(f"layer {name!r} at {found} is invalid, skipped: " + "; ".join(errors))
            continue
        if any(layer["name"] == name for layer in layers):
            warnings.append(f"layer {name!r} at {found} repeats a layer name already loaded; skipped")
            continue
        spec = manifest.get("kyber")
        if spec and version and not in_range(version, spec):
            warnings.append(f"layer {name!r} wants kyber {spec}; this is {'.'.join(map(str, version))}")
        layers.append(
            {
                "name": name,
                "path": str(found),
                "kyber": spec,
                "extensions": str(found / manifest.get("extensions", "extensions")),
                "skills": [str(expand(entry, found)) for entry in manifest.get("skills", [])],
                "records": str(found / manifest["records"]) if "records" in manifest else None,
                "config": manifest.get("config", {}),
                "slots": manifest.get("slots", {}),
            }
        )
    return layers, warnings


def is_path(skill: str) -> bool:
    return skill.endswith(".md") or "/" in skill or "\\" in skill or skill.startswith("~")


def resolve_slots(user_slots: dict, layers: list[dict], home: Path) -> tuple[dict, list[str]]:
    """The fill that wins for each slot (yours, then the first layer's), with skill paths made absolute."""
    sources = [(PERSONAL, home, user_slots)] + [(layer["name"], Path(layer["path"]), layer["slots"]) for layer in layers]
    slots: dict = {}
    warnings: list[str] = []
    for slot in SLOTS:
        for source, base, fills in sources:
            if slot not in fills:
                continue
            fill = dict(fills[slot])
            skill = fill.get("skill")
            if skill and is_path(skill):
                path = expand(skill, base)
                if path.is_dir():
                    path = path / "SKILL.md"
                fill["skill"] = str(path)
                if not path.is_file():
                    warnings.append(f"slot {slot!r} from {source}: {path} does not exist")
            slots[slot] = {"source": source, **fill}
            break
    return slots, warnings


def shipped_skills(root: Path) -> set[str]:
    return {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}


def layer_skills(root: Path, layers: list[dict]) -> tuple[dict, list[str]]:
    """Skills the layers declare, by name: the first layer to declare a name wins, and Kyber's own skills win over all."""
    shipped = shipped_skills(root)
    found: dict = {}
    warnings: list[str] = []
    for layer in layers:
        for entry in layer["skills"]:
            folder = Path(entry)
            if (folder / "SKILL.md").is_file():
                skills = [folder]
            elif folder.is_dir():
                skills = sorted(p.parent for p in folder.glob("*/SKILL.md"))
            else:
                warnings.append(f"layer {layer['name']!r} skills entry {entry} does not exist")
                continue
            for skill in skills:
                if skill.name in shipped:
                    warnings.append(f"layer {layer['name']!r} declares {skill.name!r}, which kyber ships; kyber's is used")
                elif skill.name not in found:
                    found[skill.name] = {"layer": layer["name"], "path": str(skill / "SKILL.md")}
    return found, warnings


def find_extensions(root: Path, home: Path, layers: list[dict], disabled_skills: list[str], bases: set[str]) -> dict:
    found: dict = {}
    folders = (
        [(PERSONAL, home / "extensions")]
        + [(layer["name"], Path(layer["extensions"])) for layer in layers]
        + [(BASE, root / "extensions" / BASE)]
    )
    for base in sorted(bases):
        if base in disabled_skills:
            continue
        for layer, folder in folders:
            path = folder / base / "SKILL.md"
            if path.is_file():
                found[base] = {"layer": layer, "path": str(path)}
                break
    return found


def read_available(arg: str | None) -> set[str] | None:
    if arg is None:
        return None
    text = sys.stdin.read() if arg == "-" else Path(arg).read_text(encoding="utf-8")
    return {s.strip(",") for s in text.split() if s.strip(",")}


def load(root: Path, home: Path) -> tuple[dict, dict, dict, Path | None]:
    defaults = load_json(root / "config" / "defaults.json")
    schema = load_json(root / "config" / "schema.json")
    user_path = home / "config.json"
    user = load_json(user_path) if user_path.is_file() else {}
    return defaults, schema, user, (user_path if user_path.is_file() else None)


def resolve(root: Path, home: Path, available: set[str] | None, user: dict | None = None) -> dict:
    defaults, schema, stored, user_path = load(root, home)
    user = stored if user is None else user
    source = user_path or "config/defaults.json"
    errors = validate(merge(defaults, user), schema, schema)
    if errors:
        raise ConfigError(f"merged config (defaults + {source}) is invalid:\n  " + "\n  ".join(errors))

    layers, warnings = load_layers(root, home, user.get("layers", []), schema)
    config = copy.deepcopy(defaults)
    for layer in reversed(layers):
        config = merge(config, layer["config"])
    config = merge(config, user)
    errors = validate(config, schema, schema)
    if errors:
        names = ", ".join(layer["name"] for layer in layers)
        raise ConfigError(f"merged config (defaults + layers {names} + {source}) is invalid:\n  " + "\n  ".join(errors))

    models = config.get("models", {})
    user_roles = user.get("models", {}).get("roles", {})
    roles, sources, role_warnings = resolve_roles(
        models.get("roles", {}), user_roles, models.get("budget", "large"), models.get("blocked", []), available
    )
    warnings += role_warnings
    disabled = {"skills": [], "playbooks": [], **config.get("disabled", {})}
    declared, skill_warnings = layer_skills(root, layers)
    warnings += skill_warnings
    known_skills = shipped_skills(root) | set(declared)
    known_playbooks = {p.parent.name for p in (root / "skills").glob("*/playbooks/*/PLAYBOOK.md")}
    for kind, known in (("skills", known_skills), ("playbooks", known_playbooks)):
        for name in disabled[kind]:
            if name not in known:
                warnings.append(f"disabled.{kind} names {name!r}, which neither kyber nor a layer has")
    slots, slot_warnings = resolve_slots(user.get("slots", {}), layers, home)
    warnings += slot_warnings
    checkins = config.get("checkins", "moderate")
    return {
        "checkins": checkins,
        "stops": STOPS[checkins],
        "disabled": disabled,
        "budget": models.get("budget", "large"),
        "roles": roles,
        "role_sources": sources,
        "handle": config.get("handle"),
        "layers": [{k: layer[k] for k in ("name", "path", "kyber", "records")} for layer in layers],
        "skills": {name: skill for name, skill in declared.items() if name not in disabled["skills"]},
        "extensions": find_extensions(root, home, layers, disabled["skills"], known_skills),
        "slots": slots,
        "pr": {"draft": bool(config.get("pr", {}).get("draft"))},
        "git": {"baseBranch": config.get("git", {}).get("baseBranch")},
        "ticket": config.get("ticket", {}),
        "records": str(expand(config["records"], home)) if config.get("records") else str(home / "records"),
        "sources": {
            "defaults": str(root / "config" / "defaults.json"),
            "user": str(user_path) if user_path else None,
        },
        "models_checked": available is not None,
        "warnings": warnings,
    }


def render_text(run: dict) -> str:
    layers = ", ".join(f"{layer['name']} ({layer['path']})" for layer in run["layers"]) or "none"
    lines = [
        "# kyber run config. Pass this block into every subagent kickoff.",
        f"checkins: {run['checkins']} (stops at: {', '.join(run['stops']) or 'none'})",
        f"disabled playbooks: {', '.join(run['disabled']['playbooks']) or 'none'}",
        f"disabled skills: {', '.join(run['disabled']['skills']) or 'none'}",
        f"pr.draft: {'yes' if run['pr']['draft'] else 'no'}",
        f"git.baseBranch: {run['git']['baseBranch'] or 'the repo default branch'}",
        f"records: {run['records']}",
        f"layers: {layers}",
        f"# roles (budget: {run['budget']}). These lines replace ~/.cursor/rules/pstack-models.mdc.",
    ]
    for role, value in run["roles"].items():
        lines.append(f"{role}: {', '.join(value) if isinstance(value, list) else value}")
    lines.append("# slots: a filled slot replaces the base fallback in the kyber skill's Slots section")
    for slot in SLOTS:
        fill = run["slots"].get(slot)
        if fill is None:
            lines.append(f"{slot}: base fallback")
            continue
        parts = [f"{key}={fill[key]}" for key in ("skill", "when", "pattern", "rule") if fill.get(key)]
        lines.append(f"{slot}: {'; '.join(parts)} ({fill['source']})")
    lines.append("# layer skills: available like kyber's own skills, loaded from the path")
    for name, skill in run["skills"].items():
        lines.append(f"{name}: {skill['path']} ({skill['layer']})")
    if not run["skills"]:
        lines.append("none")
    lines.append("# extensions: load the path in place of the base skill")
    for base, ext in run["extensions"].items():
        lines.append(f"{base}: {ext['path']} ({ext['layer']})")
    if not run["extensions"]:
        lines.append("none")
    for warning in run["warnings"]:
        lines.append(f"# warning: {warning}")
    if not run["models_checked"]:
        lines.append("# models: shape-checked only; slugs were not checked against this session's models")
    return "\n".join(lines)


def parse_role(arg: str, default_roles: dict) -> tuple[str, object]:
    """'ROLE=SLUG[,SLUG...]', as a list for panel roles (whose default is a list)."""
    role, sep, value = arg.partition("=")
    role = role.strip()
    slugs = [s.strip() for s in value.split(",") if s.strip()]
    if not sep or not role or not slugs:
        raise ConfigError(f"--role {arg!r} must look like 'ROLE=SLUG' or 'ROLE=SLUG,SLUG'")
    if isinstance(default_roles.get(role), list):
        return role, slugs
    if len(slugs) > 1:
        raise ConfigError(f"--role {role!r} takes one model")
    return role, slugs[0]


def setup(root: Path, home: Path, args: argparse.Namespace, available: set[str] | None) -> dict:
    defaults, schema, user, _ = load(root, home)
    user = copy.deepcopy(user)
    if args.checkins:
        user["checkins"] = args.checkins
    if args.budget:
        user.setdefault("models", {})["budget"] = args.budget
    if args.handle:
        if args.handle == "none":
            user.pop("handle", None)
        else:
            user["handle"] = args.handle
    if args.layers:
        if args.layers == "none":
            user.pop("layers", None)
        else:
            user["layers"] = [s.strip() for s in args.layers.split(",") if s.strip()]
    if args.records:
        if args.records == "none":
            user.pop("records", None)
        else:
            user["records"] = args.records
    for arg in args.role or []:
        role, value = parse_role(arg, defaults.get("models", {}).get("roles", {}))
        user.setdefault("models", {}).setdefault("roles", {})[role] = value
    user["schemaVersion"] = defaults["schemaVersion"]

    run = resolve(root, home, available, user=user)
    unavailable = [w for w in run["warnings"] if "is not an available model" in w]
    written = minimal(merge(defaults, user), defaults)
    path = home / "config.json"
    if not args.dry_run and not unavailable:
        home.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")
    return {
        "written": None if args.dry_run or unavailable else str(path),
        "config": written,
        "needs_choice": unavailable,
        "run": run,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=PLUGIN_ROOT, help="plugin root (default: this script's plugin)")
    sub = parser.add_subparsers(dest="command", required=True)
    p_resolve = sub.add_parser("resolve")
    p_resolve.add_argument("--available")
    p_resolve.add_argument("--format", choices=("text", "json"), default="text")
    p_setup = sub.add_parser("setup")
    p_setup.add_argument("--checkins", choices=tuple(STOPS))
    p_setup.add_argument("--budget", choices=tuple(BUDGET_STEPS))
    p_setup.add_argument("--handle")
    p_setup.add_argument("--layers")
    p_setup.add_argument("--records")
    p_setup.add_argument("--role", action="append")
    p_setup.add_argument("--available")
    p_setup.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        available = read_available(args.available)
        if args.command == "resolve":
            run = resolve(args.root, kyber_home(), available)
            print(render_text(run) if args.format == "text" else json.dumps(run, indent=2))
            return 0
        result = setup(args.root, kyber_home(), args, available)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 1 if result["needs_choice"] else 0


if __name__ == "__main__":
    sys.exit(main())
