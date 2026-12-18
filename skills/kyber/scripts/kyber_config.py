#!/usr/bin/env python3
"""Resolve kyber's config for a run, and write ~/.kyber/config.json for /kyber setup.

Usage:
  kyber_config.py where
  kyber_config.py export [--repo-dir DIR] [--config-repo OWNER/NAME|URL|DIR] [--create] [--push]
  kyber_config.py resolve [--available FILE] [--format text|json]
  kyber_config.py setup [--checkins LEVEL] [--budget SIZE] [--handle NAME|none]
                        [--layers PATH[,PATH...]|none] [--records PATH|none]
                        [--role 'ROLE=SLUG[,SLUG...]'] [--available FILE] [--repo DIR] [--dry-run]

`resolve` merges config/defaults.json, each team layer's config overlay, and
your config files (objects merge key by key, everything else replaces; the
first listed layer wins over later ones, and you win over every layer),
validates the result against config/schema.json, applies models.budget and
models.blocked to the roles, fills the slots, and finds the extension skill
that wins for each base skill. `--format text` prints the block the router
passes into every run.

Your config files, lowest priority first, later ones winning key by key:
~/.kyber/config.json; your config repo's config.json (read on a cloud VM, or
anywhere KYBER_CONFIG_REPO is set; named by KYBER_CONFIG_REPO, the
`.config-repo` file next to the kyber skill, or <your GitHub login>/kyber-config,
cloned into ~/.kyber/config-repo); and the workspace repo's
.kyber/config.json (the working folder's repo, or on a cloud VM the first
repo under /agent/repos that has one). A config repo or workspace file that
can't be read or breaks the schema is skipped with a warning, never a stop.

A model role takes a slug, or {"prefer": [slug, ...]}: the first slug this
session can run (per --available) is used, and with none the role runs on
inherit-parent with a warning. `--role 'bug-fix=a|b|auto'` writes the
second form.

Layers are listed in the `layers` key: each entry is a folder holding
kyber-layer.json, or a repo whose kyber/ folder holds it. A layer's `skills`
list declares skills it brings (each entry a skill folder or a folder of
them); they count as base skills, so they can be disabled and extended.
Extensions are found in ~/.kyber/extensions/ (personal), then each layer's
extensions folder in order, then this plugin's extensions/base/. A broken
layer is skipped with a warning; it never stops a run.

`setup` folds the given answers into ~/.kyber/config.json (or, with --repo DIR,
DIR/.kyber/config.json), validates the merged config, and writes only the keys
that differ from the defaults. On a cloud VM only roles you set can make it
ask for a model; the defaults fall back to inherit-parent.

`export` publishes ~/.kyber/config.json for cloud runs: --repo-dir writes a
repo's .kyber/config.json, and --config-repo writes config.json into your
config repo and commits it. Nothing leaves this machine without --push;
--create makes the config repo (private, through gh) when it doesn't exist.

--available names a file of model slugs this session can pass to Task, one per
line or whitespace separated ("-" reads stdin). With it, every resolved slug is
checked; without it, slugs are checked for shape only.

`where` prints the plugin root, whether this is a Cursor Cloud Agent VM, and
the config files in force. On a cloud VM it first fast-forwards a clean Kyber
checkout on its default branch (`refresh` in its JSON; KYBER_NO_UPDATE=1 turns
it off), because the environment's snapshot holds the Kyber of when it was
built. On a cloud VM the synced skills' `.plugin-root`
names a folder that isn't there, so the root is a Kyber checkout in the
workspace, else a clone made into ~/.kyber/kyber. KYBER_CLOUD=1 or 0 overrides
the cloud detection; KYBER_CLONE names a checkout to use; KYBER_WORKSPACE names
the folder of workspace repos (default /agent/repos); KYBER_REPO_URL names the
repo to clone.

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
import time
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
POINTER = SKILL_DIR / ".plugin-root"
REPO_URL = "https://github.com/bdegrieckonestream/Kyber.git"
WORKSPACE_REPOS = Path("/agent/repos")
CLOUD_PREFIX = "CLOUD_AGENT_"


def workspace_repos() -> Path:
    return Path(os.environ.get("KYBER_WORKSPACE") or WORKSPACE_REPOS)


def is_cloud(env: dict | None = None) -> bool:
    """Whether this is a Cursor Cloud Agent VM: KYBER_CLOUD (on or off) decides, else its CLOUD_AGENT_* variables or /agent/repos."""
    env = os.environ if env is None else env
    forced = env.get("KYBER_CLOUD")
    if forced:
        return forced.strip().lower() not in ("0", "false", "no") # pragma: allowlist secret
    return any(key.startswith(CLOUD_PREFIX) for key in env) or WORKSPACE_REPOS.is_dir()


def is_kyber_clone(folder: Path, strict: bool = False) -> bool:  # pragma: allowlist secret
    """A Kyber plugin root: it has .cursor-plugin/plugin.json (named kyber, when strict)."""
    manifest = folder / ".cursor-plugin" / "plugin.json"
    if not manifest.is_file():
        return False  # pragma: allowlist secret
    if not strict:
        return True  # pragma: allowlist secret
    try:
        return json.loads(manifest.read_text(encoding="utf-8")).get("name") == "kyber"
    except (OSError, ValueError, AttributeError):
        return False  # pragma: allowlist secret


def workspace_checkout(cwd: Path | None = None, repos: Path | None = None) -> Path | None:
    """A Kyber checkout in the workspace: the working folder or a parent of it, else a repo under /agent/repos."""
    here = (cwd or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if is_kyber_clone(folder, strict=True):  # pragma: allowlist secret
            return folder
    base = workspace_repos() if repos is None else repos
    for folder in sorted(base.glob("*")) if base.is_dir() else []:
        if is_kyber_clone(folder, strict=True):  # pragma: allowlist secret
            return folder
    return None


GITHUB_SLUG = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
TOKEN_VARS = ("KYBER_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")


def repo_url(spec: str) -> str:
    """A clone source: an owner/name GitHub repo becomes its https URL; a URL or local path stays as written."""
    if GITHUB_SLUG.fullmatch(spec) and not Path(spec).expanduser().exists():
        return f"https://github.com/{spec}.git"
    return str(Path(spec).expanduser()) if Path(spec).expanduser().exists() else spec


def run_git(args: list[str], cwd: Path | None = None, timeout: int = 120):
    import subprocess

    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout,  # pragma: allowlist secret
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
    except FileNotFoundError:
        raise OSError("git isn't installed on this machine") from None
    except subprocess.TimeoutExpired:
        raise OSError(f"git {args[0]} timed out after {timeout} seconds (no network?)") from None


def last_line(proc) -> str:
    lines = (proc.stderr or proc.stdout or "").strip().splitlines()
    return lines[-1] if lines else f"exit {proc.returncode}"


def clone_repo(spec: str, dest: Path, depth: int | None = 1, env: dict | None = None) -> None:
    """Clone spec (URL, owner/name or local path) into dest, through a temporary folder so a failed clone leaves nothing.

    Plain `git clone` first (it uses whatever credentials the machine has), then
    `gh repo clone` for a GitHub repo, then a token from KYBER_GITHUB_TOKEN,
    GH_TOKEN or GITHUB_TOKEN. Raises OSError with the last failure.
    """
    import base64
    import shutil
    import subprocess

    env = os.environ if env is None else env
    url = repo_url(spec)
    staging = dest.with_name(dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
    shallow = ["--depth", str(depth)] if depth else []
    attempts = [("git clone", ["git", "clone", *shallow, url, str(staging)])]
    if url.startswith("https://github.com/"):
        slug = url[len("https://github.com/"):].removesuffix(".git")
        if shutil.which("gh"):
            attempts.append(("gh repo clone", ["gh", "repo", "clone", slug, str(staging), "--", *shallow]))
        token = next((env[v] for v in TOKEN_VARS if env.get(v)), None)
        if token:
            header = base64.b64encode(f"x-access-token:{token}".encode()).decode()
            attempts.append(("git clone with a token", ["git", "-c", f"http.extraHeader=Authorization: Basic {header}", "clone", *shallow, url, str(staging)]))
    failure = ""
    for label, command in attempts:
        shutil.rmtree(staging, ignore_errors=True)  # pragma: allowlist secret
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=180, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})  # pragma: allowlist secret
        except FileNotFoundError:
            failure = f"{command[0]} isn't installed on this machine"
            continue
        except subprocess.TimeoutExpired:
            failure = f"{label} timed out after 180 seconds (no network?)"
            continue
        if proc.returncode == 0:
            staging.rename(dest)
            return
        failure = f"{label} failed: {last_line(proc)}"
    shutil.rmtree(staging, ignore_errors=True)  # pragma: allowlist secret
    raise OSError(failure)


def kyber_home() -> Path:
    """~/.kyber, or $KYBER_HOME. On a cloud VM with a read-only home, a temp folder instead."""
    if os.environ.get("KYBER_HOME"):
        return Path(os.environ["KYBER_HOME"])
    home = Path.home()
    if is_cloud() and not os.access(home, os.W_OK):
        import tempfile

        return Path(tempfile.gettempdir()) / "kyber-home"
    return home / ".kyber"


def cloud_root(env: dict, notes: list[str]) -> Path:
    """Where `<root>` is on a cloud VM whose synced skills have no usable clone beside them."""
    explicit = env.get("KYBER_CLONE")
    if explicit and is_kyber_clone(Path(explicit).expanduser()):
        return Path(explicit).expanduser()
    found = workspace_checkout()
    if found:
        notes.append(f"using the Kyber checkout in the workspace: {found}")
        return found
    home = Path(env["KYBER_HOME"]) if env.get("KYBER_HOME") else kyber_home()
    dest = home / "kyber"
    if is_kyber_clone(dest):
        return dest
    url = env.get("KYBER_REPO_URL") or REPO_URL
    try:
        clone_repo(url, dest, env=env)
    except OSError as exc:
        sys.exit(
            f"kyber: this skill's plugin root isn't on this machine, and cloning {url} into {dest} failed: {exc}.\n"
            f"Fix one of: allow network access to GitHub for this run; put a Kyber checkout in the workspace "
            f"(or set KYBER_CLONE to one); or clone {url} to {dest} yourself."
        )
    notes.append(f"cloned Kyber into {dest}")
    return dest


def find_plugin_root(pointer: Path | None = None, env: dict | None = None, notes: list[str] | None = None) -> Path:
    """The Kyber clone: two folders above this skill, or the folder `.plugin-root` names.

    scripts/install-skills copies the skills into ~/.cursor/skills for setups
    where plugins are off. There the skill folder no longer sits in the clone,
    so the installer writes the clone's path into `.plugin-root` next to
    SKILL.md.

    On a Cursor Cloud Agent VM the synced skills carry that pointer to a
    folder that only exists on the person's machine. There the root is found
    again: a Kyber checkout in the workspace, else ~/.kyber/kyber, else a fresh
    clone of Kyber into it. Off the cloud a bad pointer stops with a fix.
    """
    env = os.environ if env is None else env
    notes = [] if notes is None else notes
    pointer = POINTER if pointer is None else pointer
    default = SKILL_DIR.parents[1]
    if pointer.is_file():
        root = Path(pointer.read_text(encoding="utf-8-sig").strip()).expanduser()
        if is_kyber_clone(root):
            return root
        if not is_cloud(env):
            sys.exit(f"kyber: {pointer} names {root}, which isn't a Kyber clone; rerun scripts/install-skills.ps1 (or .sh) from the clone")
        notes.append(f"{pointer} names {root}, which isn't on this machine")
        return cloud_root(env, notes)
    if is_kyber_clone(default) or not is_cloud(env):
        return default
    notes.append(f"no Kyber clone two folders above {SKILL_DIR}")
    return cloud_root(env, notes)


ROOT_NOTES: list[str] = []
PLUGIN_ROOT = find_plugin_root(notes=ROOT_NOTES)
for _note in ROOT_NOTES[-1:]:
    print(f"kyber: {_note}", file=sys.stderr)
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
    "integer": int,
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
    if "anyOf" in schema:
        tried = [validate(value, option, root, where) for option in schema["anyOf"]]
        if all(tried):
            return [f"{where} {value!r} matches none of the allowed forms: " + " | ".join("; ".join(t) for t in tried)]
    if "not" in schema and not validate(value, schema["not"], root, where):
        return [f"{where} {value!r} is not allowed"]
    if "const" in schema and value != schema["const"]:
        return [f"{where} must be {schema['const']!r}, got {value!r}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{where} must be one of {', '.join(map(str, schema['enum']))}, got {value!r}"]
    kind = schema.get("type")
    if kind and (not isinstance(value, JSON_TYPES[kind]) or (kind == "integer" and isinstance(value, bool))):
        return [f"{where} must be a {kind}, got {value!r}"]
    if kind == "integer" and value < schema.get("minimum", value):
        errors.append(f"{where} must be at least {schema['minimum']}, got {value!r}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties")
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}.{key} is required")
        for key, sub in value.items():
            if "propertyNames" in schema:
                errors += validate(key, schema["propertyNames"], root, f"{where} key")
            if key in props:
                errors += validate(sub, props[key], root, f"{where}.{key}")
            elif extra is False:
                errors.append(f"{where}.{key} is not a known key")
            elif isinstance(extra, dict):
                errors += validate(sub, extra, root, f"{where}.{key}")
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


def candidates(value: object) -> list[str]:
    """The slugs a role entry accepts, best first: a slug, or {"prefer": [slug, ...]}."""
    if isinstance(value, dict):
        return [slug for slug in value.get("prefer", []) if isinstance(slug, str)]
    return [value] if isinstance(value, str) else []


def pick(role: str, value: object, from_user: bool, steps: int, blocked: list[str], available: set[str] | None) -> tuple[str | None, list[str]]:
    """The first candidate this session can run, else None and a warning on why none could (a role never fails a run)."""
    skipped: list[str] = []
    options = candidates(value)
    for slug in options:
        if slug in PARENT_ALIASES:
            return slug, []
        target = slug if from_user else shift(slug, steps)
        final, ok = snap(target, available)
        if not ok:
            skipped.append(f"{target} is not an available model")
            continue
        if any(fnmatch.fnmatchcase(final, pattern) for pattern in blocked):
            skipped.append(f"{final} is blocked by models.blocked")
            continue
        return final, []
    return None, [f"role {role!r}: " + ("; ".join(skipped) or "no model named")]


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
        if isinstance(value, list):
            out: list[str] = []
            for entry in value:
                slug, warn = pick(role, entry, from_user, steps, blocked, available)
                warnings += [f"{w}; dropped from the panel" for w in warn]
                if slug and slug not in out:
                    out.append(slug)
            if not out:
                warnings.append(f"role {role!r}: no panel model is available; using {FALLBACK}")
            resolved[role] = out or [FALLBACK]
        else:
            slug, warn = pick(role, value, from_user, steps, blocked, available)
            warnings += [f"{w}; using {FALLBACK}" for w in warn]
            resolved[role] = slug or FALLBACK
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


CONFIG_REPO_NAME = "kyber-config"
FRESH_SECONDS = 300


def find_repo_config(cwd: Path | None = None, repos: Path | None = None, cloud: bool | None = None) -> Path | None:
    """A repo's `.kyber/config.json`: the working folder's repo (any parent folder), else, on a cloud VM, the first repo under /agent/repos that has one."""
    here = (cwd or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        found = folder / ".kyber" / "config.json"
        if found.is_file():
            return found
    base = workspace_repos() if repos is None else repos
    if (is_cloud() if cloud is None else cloud) and base.is_dir():
        for folder in sorted(base.glob("*")):
            if (folder / ".kyber" / "config.json").is_file():
                return folder / ".kyber" / "config.json"
    return None


def config_repo_spec(env: dict | None = None) -> tuple[str | None, str]:
    """Where your config repo is: KYBER_CONFIG_REPO, else the `.config-repo` file next to the kyber skill, else <your GitHub login>/kyber-config."""
    env = os.environ if env is None else env
    named = (env.get("KYBER_CONFIG_REPO") or "").strip()
    if named:
        return (None, "KYBER_CONFIG_REPO=none") if named.lower() in ("none", "0", "off") else (named, "KYBER_CONFIG_REPO")
    marker = SKILL_DIR / ".config-repo"
    if marker.is_file():
        text = marker.read_text(encoding="utf-8-sig").strip()
        if text:
            return text, str(marker)
    import shutil
    import subprocess

    if shutil.which("gh"):
        try:
            proc = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, timeout=20)  # pragma: allowlist secret
        except (OSError, subprocess.TimeoutExpired):
            return None, "no config repo named"
        login = proc.stdout.strip()
        if proc.returncode == 0 and login:
            return f"{login}/{CONFIG_REPO_NAME}", "your GitHub login"
    return None, "no config repo named"


def sync_config_repo(spec: str, home: Path, pull: bool = True) -> Path:  # pragma: allowlist secret
    """Clone your config repo into <home>/config-repo (or pull it, at most every few minutes). Raises OSError."""
    dest = home / "config-repo"
    if (dest / ".git").exists():
        fetched = dest / ".git" / "FETCH_HEAD"
        if pull and not (fetched.exists() and time.time() - fetched.stat().st_mtime < FRESH_SECONDS):
            proc = run_git(["pull", "--ff-only", "-q"], cwd=dest, timeout=60)
            if proc.returncode:
                raise OSError(f"git pull failed: {last_line(proc)}")
        return dest
    clone_repo(spec, dest, depth=1)
    return dest


def config_sources(home: Path) -> tuple[list[tuple[str, Path]], list[str]]:
    """The config files in force, lowest priority first, and warnings about ones that couldn't be read.

    1. ~/.kyber/config.json (yours; the only one a local run reads, with 2 and 3 when present)
    2. your config repo's config.json, read on a cloud VM or when KYBER_CONFIG_REPO is set
    3. the workspace repo's .kyber/config.json
    Later files win key by key. Nothing here stops a run: an unreadable config repo is a warning.
    """
    sources: list[tuple[str, Path]] = []
    warnings: list[str] = []
    personal = home / "config.json"
    if personal.is_file():
        sources.append(("personal", personal))
    explicit = bool(os.environ.get("KYBER_CONFIG_REPO", "").strip())
    if is_cloud() or explicit:
        spec, via = config_repo_spec()
        if spec:
            try:
                folder = sync_config_repo(spec, home)
            except OSError as exc:
                folder = home / "config-repo"
                if via != "your GitHub login":
                    warnings.append(f"couldn't update your config repo {spec} ({via}): {exc}" + ("; using the copy already on this machine" if (folder / "config.json").is_file() else ""))
            if (folder / "config.json").is_file():
                sources.append(("config repo", folder / "config.json"))
            elif via != "your GitHub login" and not any("config repo" in w for w in warnings):
                warnings.append(f"your config repo {spec} ({via}) has no config.json")
    repo = find_repo_config()
    if repo:
        sources.append(("repo", repo))
    return sources, warnings


def load_personal(home: Path) -> dict:
    path = home / "config.json"
    return load_json(path) if path.is_file() else {}


def read_user(home: Path, defaults: dict | None = None, schema: dict | None = None) -> tuple[dict, list[tuple[str, Path]], list[str]]:
    """Your merged config, the files it came from, and warnings.

    A config repo or workspace repo file that isn't valid (JSON, or the
    schema, when `schema` is given) is skipped with a warning: a run isn't
    stopped by a file somebody else may have committed. Your own
    ~/.kyber/config.json still stops the run with its errors.
    """
    sources, warnings = config_sources(home)
    user: dict = {}
    used: list[tuple[str, Path]] = []
    for kind, path in sources:
        try:
            data = load_json(path)
            problems = validate(merge(defaults, data), schema, schema) if kind != "personal" and schema is not None else []
        except ConfigError as exc:
            if kind == "personal":
                raise
            warnings.append(f"skipped {path} ({kind}): {exc}")
            continue
        if problems:
            warnings.append(f"skipped {path} ({kind}): " + "; ".join(problems))
            continue
        user = merge(user, data)
        used.append((kind, path))
    return user, used, warnings


def load(root: Path, home: Path) -> tuple[dict, dict, dict, Path | None]:
    """Defaults, schema, your merged config and the path of the highest-priority file in it (see config_sources)."""
    defaults = load_json(root / "config" / "defaults.json")
    schema = load_json(root / "config" / "schema.json")
    user, sources, _ = read_user(home, defaults, schema)
    return defaults, schema, user, (sources[-1][1] if sources else None)


def resolve(root: Path, home: Path, available: set[str] | None, user: dict | None = None) -> dict:
    defaults = load_json(root / "config" / "defaults.json")
    schema = load_json(root / "config" / "schema.json")
    stored, used, source_warnings = read_user(home, defaults, schema) if user is None else ({}, [], [])
    user = stored if user is None else user
    user_path = used[-1][1] if used else None
    source = " + ".join(str(path) for _, path in used) or "config/defaults.json"
    errors = validate(merge(defaults, user), schema, schema)
    if errors:
        raise ConfigError(f"merged config (defaults + {source}) is invalid:\n  " + "\n  ".join(errors))

    layers, warnings = load_layers(root, home, user.get("layers", []), schema)
    warnings = source_warnings + warnings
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
        "pr": {"draft": bool(config.get("pr", {}).get("draft")), "repos": config.get("pr", {}).get("repos", {})},
        "git": {"baseBranch": config.get("git", {}).get("baseBranch")},
        "ticket": config.get("ticket", {}),
        "records": str(expand(config["records"], home)) if config.get("records") else str(home / "records"),
        "sources": {
            "defaults": str(root / "config" / "defaults.json"),
            "user": str(user_path) if user_path else None,
            "configs": [{"kind": kind, "path": str(path)} for kind, path in used],
        },
        "cloud": is_cloud(),
        "configFound": bool(used),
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
        f"config: {', '.join(c['path'] for c in run['sources']['configs']) or 'none (defaults)'}",
        f"pr.draft: {'yes' if run['pr']['draft'] else 'no'}",
        f"pr.repos: {', '.join(run['pr']['repos']) or 'none'} (kyber_pr_meta.py sets their reviewers, labels and milestone)",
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
    if run["cloud"] and not run["configFound"]:
        lines.append(
            "# warning: no Kyber config found on this cloud VM (looked in ~/.kyber/config.json, your config repo, "
            "and .kyber/config.json in the workspace). These are the defaults. Tell the user once, then follow "
            "references/setup.md, Cloud Agent VMs: run setup with them now and write .kyber/config.json to the repo."
        )
    for warning in run["warnings"]:
        lines.append(f"# warning: {warning}")
    if not run["models_checked"]:
        lines.append("# models: shape-checked only; slugs were not checked against this session's models")
    return "\n".join(lines)


def parse_role(arg: str, default_roles: dict) -> tuple[str, object]:
    """'ROLE=SLUG[,SLUG...]', as a list for panel roles (whose default is a list).

    A slug may carry fallbacks, `a|b|auto`: the first this session can run wins.
    """
    role, sep, value = arg.partition("=")
    role = role.strip()
    entries: list[object] = []
    for part in value.split(","):
        choices = [c.strip() for c in part.split("|") if c.strip()]
        if choices:
            entries.append(choices[0] if len(choices) == 1 else {"prefer": choices})
    if not sep or not role or not entries:
        raise ConfigError(f"--role {arg!r} must look like 'ROLE=SLUG' or 'ROLE=SLUG,SLUG' (use SLUG|SLUG for fallbacks)")
    if isinstance(default_roles.get(role), list):
        return role, entries
    if len(entries) > 1:
        raise ConfigError(f"--role {role!r} takes one model; give fallbacks as SLUG|SLUG")
    return role, entries[0]


def unavailable_warnings(run: dict, user_roles: dict, cloud: bool) -> list[str]:
    """Warnings setup must ask about. On a cloud VM only roles you set count: the defaults fall back to inherit-parent."""
    found = [w for w in run["warnings"] if "is not an available model" in w]
    if not cloud:
        return found
    return [w for w in found if any(w.startswith(f"role {role!r}:") for role in user_roles)]


def setup(root: Path, home: Path, args: argparse.Namespace, available: set[str] | None) -> dict:
    defaults = load_json(root / "config" / "defaults.json")
    repo = getattr(args, "repo", None)
    path = Path(repo).expanduser() / ".kyber" / "config.json" if repo else home / "config.json"
    user = copy.deepcopy(load_json(path) if path.is_file() else {})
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

    cloud = is_cloud()
    run = resolve(root, home, available, user=user)
    unavailable = unavailable_warnings(run, user.get("models", {}).get("roles", {}), cloud)
    written = minimal(merge(defaults, user), defaults)
    if not args.dry_run and not unavailable:
        path.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
        path.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")
    note = None
    if cloud and not repo:
        note = (
            "This is a cloud VM: the config was written to its home folder and is gone when the VM is. "
            "To keep it, rerun with --repo <repo folder> to write .kyber/config.json there and commit it, "
            "or export it to your config repo from a local run (kyber_config.py export --config-repo)."
        )
    return {
        "written": None if args.dry_run or unavailable else str(path),
        "config": written,
        "needs_choice": unavailable,
        "persists": bool(repo) or not cloud,
        "note": note,
        "run": run,
    }


def commit_all(folder: Path, message: str) -> bool:
    """Commit what changed in a git folder; False when there was nothing to commit."""  # pragma: allowlist secret
    run_git(["add", "-A"], cwd=folder)
    if not run_git(["status", "--porcelain"], cwd=folder).stdout.strip():
        return False  # pragma: allowlist secret
    identity = ["-c", "user.name=Kyber", "-c", "user.email=kyber@users.noreply.github.com"]
    configured = run_git(["config", "user.email"], cwd=folder).stdout.strip()
    proc = run_git([*([] if configured else identity), "commit", "-q", "-m", message], cwd=folder)
    if proc.returncode:
        raise ConfigError(f"git commit failed in {folder}: {last_line(proc)}")
    return True  # pragma: allowlist secret


def export(home: Path, args: argparse.Namespace) -> dict:
    """Publish ~/.kyber/config.json where a cloud VM can read it: a repo's .kyber/config.json and/or your config repo."""
    import subprocess

    personal = home / "config.json"
    if not personal.is_file():
        raise ConfigError(f"{personal} doesn't exist; run /kyber setup on this machine first, then export")
    data = load_json(personal)
    text = json.dumps(data, indent=2) + "\n"
    result: dict = {"source": str(personal), "repoFile": None, "configRepo": None, "pushed": False, "committed": False}  # pragma: allowlist secret
    if not args.repo_dir and not args.config_repo:
        raise ConfigError("name a target: --repo-dir <repo folder> and/or --config-repo <owner/name|URL|folder>")
    if args.repo_dir:
        target = Path(args.repo_dir).expanduser() / ".kyber" / "config.json"
        target.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
        target.write_text(text, encoding="utf-8")
        result["repoFile"] = str(target)
    if args.config_repo:
        spec = args.config_repo
        folder = home / "config-repo"
        try:
            sync_config_repo(spec, home)
        except OSError as exc:
            if not args.create or not GITHUB_SLUG.fullmatch(spec):
                raise ConfigError(
                    f"couldn't clone {spec}: {exc}. Create it first as a private GitHub repo, or rerun with --create (needs gh signed in)."
                ) from exc
            proc = subprocess.run(["gh", "repo", "create", spec, "--private", "--description", "Kyber config"], capture_output=True, text=True, timeout=60)  # pragma: allowlist secret
            if proc.returncode:
                raise ConfigError(f"gh repo create {spec} failed: {last_line(proc)}") from exc
            try:
                clone_repo(spec, folder, depth=None)
            except OSError as again:
                raise ConfigError(f"created {spec} but couldn't clone it: {again}") from again
        (folder / "config.json").write_text(text, encoding="utf-8")
        result["configRepo"] = spec
        result["committed"] = commit_all(folder, "Update Kyber config")
        if args.push:
            proc = run_git(["push", "-q", "-u", "origin", "HEAD"], cwd=folder, timeout=120)
            if proc.returncode:
                raise ConfigError(f"git push failed in {folder}: {last_line(proc)}. The commit is saved there; push it yourself.")
            result["pushed"] = True  # pragma: allowlist secret
        try:
            (SKILL_DIR / ".config-repo").write_text(spec + "\n", encoding="utf-8")
            result["remembered"] = str(SKILL_DIR / ".config-repo")
        except OSError:
            result["remembered"] = None
    return result


def refresh_checkout(root: Path, env: dict | None = None) -> dict:
    """Fast-forward a cloud VM's Kyber checkout to its remote default branch, so a run doesn't use the snapshot's copy.

    A cloud environment clones its repos when its snapshot is built and every run reuses that checkout, so a run
    started after a Kyber merge still loads the Kyber of the last snapshot. Only a clean checkout on the remote's
    default branch moves, and only by fast-forward: a branch someone is working on, local edits or local commits are
    left alone. KYBER_NO_UPDATE=1 turns it off. Never raises; the result says what happened.
    """
    env = os.environ if env is None else env
    if (env.get("KYBER_NO_UPDATE") or "").strip().lower() in ("1", "true", "yes"):  # pragma: allowlist secret
        return {"skipped": "KYBER_NO_UPDATE is set"}
    if not (root / ".git").exists():
        return {"skipped": f"{root} is not a git checkout"}

    def out(*args: str, timeout: int = 30) -> tuple[int, str]:
        try:
            proc = run_git(list(args), cwd=root, timeout=timeout)
        except OSError as exc:
            return 1, str(exc)
        return proc.returncode, (proc.stdout if proc.returncode == 0 else last_line(proc)).strip()

    code, branch = out("symbolic-ref", "-q", "--short", "HEAD")
    if code:
        return {"skipped": "the checkout is not on a branch"}
    code, remote_head = out("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    default = remote_head.split("/", 1)[1] if not code and "/" in remote_head else None
    if (branch != default) if default else (branch not in ("main", "master")):
        return {"skipped": f"the checkout is on {branch}, not the default branch"}
    code, dirty = out("status", "--porcelain", "--untracked-files=no")
    if code or dirty:
        return {"skipped": "the checkout has local changes"}
    _, before = out("rev-parse", "HEAD")
    old_version = plugin_version(root)
    code, err = out("fetch", "-q", "origin", branch, timeout=90)
    if code:
        return {"skipped": f"git fetch failed: {err}", "commit": before[:7]}
    code, err = out("merge", "--ff-only", "-q", "FETCH_HEAD")
    if code:
        return {"skipped": f"can't fast-forward {branch}: {err}", "commit": before[:7]}
    _, after = out("rev-parse", "HEAD")
    return {"updated": before != after, "branch": branch, "from": before[:7], "to": after[:7], "fromVersion": old_version, "toVersion": plugin_version(root)}


def where(root: Path, home: Path) -> dict:
    """What a run needs to know first: the plugin root, whether this is a cloud VM, and which config files apply."""
    refresh = refresh_checkout(root) if is_cloud() else None
    if refresh and refresh.get("updated"):
        print(f"kyber: updated {root} from {refresh['from']} ({refresh['fromVersion']}) to {refresh['to']} ({refresh['toVersion']})", file=sys.stderr)
    sources, warnings = config_sources(home)
    cloud = is_cloud()
    return {
        "root": str(root),
        "version": plugin_version(root),
        "refresh": refresh,
        "notes": ROOT_NOTES,
        "cloud": cloud,
        "home": str(home),
        "configFound": bool(sources),
        "configs": [{"kind": kind, "path": str(path)} for kind, path in sources],
        "warnings": warnings,
        "workspaceRepo": str(workspace_repo()) if workspace_repo() else None,
    }


def workspace_repo() -> Path | None:
    """The repo being worked on: the git top folder of the working folder, else the only repo under /agent/repos."""
    here = Path.cwd().resolve()
    for folder in (here, *here.parents):
        if (folder / ".git").exists():
            return folder
    base = workspace_repos()
    repos = sorted(p for p in base.glob("*") if (p / ".git").exists()) if base.is_dir() else []
    return repos[0] if len(repos) == 1 else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=PLUGIN_ROOT, help="plugin root (default: this script's plugin)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("where")
    p_export = sub.add_parser("export")
    p_export.add_argument("--repo-dir", help="write <folder>/.kyber/config.json (commit it in that repo)")
    p_export.add_argument("--config-repo", help="your config repo (owner/name, URL or folder): config.json at its root, committed")
    p_export.add_argument("--create", action="store_true", help="create the config repo as a private GitHub repo when it doesn't exist (gh)")  # pragma: allowlist secret
    p_export.add_argument("--push", action="store_true", help="push the commit to the config repo; nothing leaves this machine without it")  # pragma: allowlist secret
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
    p_setup.add_argument("--repo", help="write <repo>/.kyber/config.json instead of ~/.kyber/config.json (for cloud runs)")
    p_setup.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.command == "where":
            print(json.dumps(where(args.root, kyber_home()), indent=2))
            return 0
        if args.command == "export":
            print(json.dumps(export(kyber_home(), args), indent=2))
            return 0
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
