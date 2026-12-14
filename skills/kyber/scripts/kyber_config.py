#!/usr/bin/env python3
"""Resolve kyber's config for a run, and write ~/.kyber/config.json for /kyber setup.

Usage:
  kyber_config.py resolve [--available FILE] [--format text|json]
  kyber_config.py setup [--checkins LEVEL] [--budget SIZE] [--handle NAME|none]
                        [--role 'ROLE=SLUG[,SLUG...]'] [--available FILE] [--dry-run]

`resolve` merges config/defaults.json with ~/.kyber/config.json (objects merge
key by key, everything else replaces), validates the result against
config/schema.json, applies models.budget and models.blocked to the roles, and
finds the extension skill that wins for each base skill (personal, then team,
then none). `--format text` prints the block the router passes into every run.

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

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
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
TEAM_OWNER = "kyber"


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


def find_extensions(root: Path, handle: str | None, disabled_skills: list[str]) -> dict:
    found: dict = {}
    skills = root / "skills"
    if not skills.is_dir():
        return found
    for base in sorted(p.parent.name for p in skills.glob("*/SKILL.md")):
        if base in disabled_skills:
            continue
        layers = ([(handle, "personal")] if handle else []) + [(TEAM_OWNER, "team")]
        for owner, layer in layers:
            path = root / "extensions" / owner / base / "SKILL.md"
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
    config = merge(defaults, user)
    errors = validate(config, schema, schema)
    if errors:
        source = user_path or "config/defaults.json"
        raise ConfigError(f"merged config (defaults + {source}) is invalid:\n  " + "\n  ".join(errors))

    models = config.get("models", {})
    user_roles = user.get("models", {}).get("roles", {})
    roles, sources, warnings = resolve_roles(
        models.get("roles", {}), user_roles, models.get("budget", "large"), models.get("blocked", []), available
    )
    disabled = {"skills": [], "playbooks": [], **config.get("disabled", {})}
    known_skills = {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}
    known_playbooks = {p.parent.name for p in (root / "skills").glob("*/playbooks/*/PLAYBOOK.md")}
    for kind, known in (("skills", known_skills), ("playbooks", known_playbooks)):
        for name in disabled[kind]:
            if name not in known:
                warnings.append(f"disabled.{kind} names {name!r}, which kyber does not ship")
    handle = config.get("handle")
    checkins = config.get("checkins", "moderate")
    return {
        "checkins": checkins,
        "stops": STOPS[checkins],
        "disabled": disabled,
        "budget": models.get("budget", "large"),
        "roles": roles,
        "role_sources": sources,
        "handle": handle,
        "extensions": find_extensions(root, handle, disabled["skills"]),
        "ticket": config.get("ticket", {}),
        "sources": {
            "defaults": str(root / "config" / "defaults.json"),
            "user": str(user_path) if user_path else None,
        },
        "models_checked": available is not None,
        "warnings": warnings,
    }


def render_text(run: dict) -> str:
    lines = [
        "# kyber run config. Pass this block into every subagent kickoff.",
        f"checkins: {run['checkins']} (stops at: {', '.join(run['stops']) or 'none'})",
        f"disabled playbooks: {', '.join(run['disabled']['playbooks']) or 'none'}",
        f"disabled skills: {', '.join(run['disabled']['skills']) or 'none'}",
        f"# roles (budget: {run['budget']}). These lines replace ~/.cursor/rules/pstack-models.mdc.",
    ]
    for role, value in run["roles"].items():
        lines.append(f"{role}: {', '.join(value) if isinstance(value, list) else value}")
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
