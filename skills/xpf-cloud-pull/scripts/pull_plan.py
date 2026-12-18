"""Plan a pull of several projects from one environment into one local stack, for cloud_pull.ps1.

  plan    resolves each --projects entry, a project ID or a project Name from the cloud framework's Project table, to
          its ID. With --local (Kyber's SQL-authentication import) it also works out which projects the local stack
          already holds from this environment: listed in the stack record for this environment, with a Project row in
          the local framework and a local FOR_<id> database. Prints one line per step, then one JSON object last:

            {"requested": [...], "keep": [...], "new": [...], "import": [...], "pull": true|false}  # pragma: allowlist secret

          keep is every project the stack holds after the pull, and is the pull's --project-ids: xperiflow's
          subset-cleanup deletes every framework Project row not in it, so a project added to the stack is pulled with
          the ones already there. new is the requested projects not already there, whose containers are copied.
          import is the projects whose FOR_<id> database is imported (new, or none with --resume). pull is false when  # pragma: allowlist secret
          every requested project is already there: nothing is imported or pulled, and the engine check runs on keep.
          --force (the pull's --force-export) counts every requested project as new.
  record  after a pull: writes the stack record (the environment and the kept project IDs).

The stack record is <xperiflow>/environment/cloud_sync/work/kyber-stack.json, beside the pull's bacpacs. A stack whose
record names another environment holds that environment's framework; the pull replaces it, so none of its projects
count as already there. A project in the record that the local SQL Server no longer has is pulled again. The cloud and
the local SQL Server are only read, and only when needed: a name to resolve, or a record that lists projects for this
environment. Run with the pull's Python at the checkout's root. Never prints a password. Exits 1 with the failed step.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

RECORD = Path("environment") / "cloud_sync" / "work" / "kyber-stack.json"
FIREWALL = "40615"


def report(level: str, what: str, detail: str) -> None:
    print(f"{level:<4}  {what:<16} {detail}", flush=True)  # pragma: allowlist secret


def odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


class StepFailed(RuntimeError):
    """A step failed; the message is safe to print."""


class ICloudProjects(ABC):
    @abstractmethod
    def ids_named(self, name: str) -> list[int]:
        """The IDs of the cloud framework's Project rows with this Name."""


class ILocalStack(ABC):
    @abstractmethod
    def project_ids(self) -> set[int]:
        """The IDs of the local framework's Project rows."""

    @abstractmethod
    def databases(self) -> set[str]: ...


class IStackRecord(ABC):
    @abstractmethod
    def load(self) -> tuple[str, list[int]] | None:
        """The environment and project IDs the stack was last pulled with, or None."""

    @abstractmethod
    def save(self, source_env: str, project_ids: list[int]) -> None: ...


@dataclass(frozen=True)  # pragma: allowlist secret
class Plan:
    requested: list[int]
    keep: list[int]
    new: list[int]
    to_import: list[int]
    pull: bool

    def as_json(self) -> str:
        return json.dumps({"requested": self.requested, "keep": self.keep, "new": self.new, "import": self.to_import, "pull": self.pull})


def parse_refs(text: str) -> list[str]:
    return list(dict.fromkeys(r.strip() for r in text.split(",") if r.strip()))


class PullPlanner:
    def __init__(self, source_env: str, cloud: Callable[[], ICloudProjects], local: Callable[[], ILocalStack], record: IStackRecord) -> None:
        self._env = source_env
        self._cloud = cloud
        self._local = local
        self._record = record

    def resolve(self, refs: list[str]) -> list[int]:
        out: list[int] = []
        cloud: ICloudProjects | None = None
        for ref in refs:
            if ref.isdigit():
                out.append(int(ref))
                continue
            cloud = cloud or self._cloud()
            ids = cloud.ids_named(ref)
            if not ids:
                raise StepFailed(f"no project named {ref!r} in {self._env}'s cloud framework; pass its ID, or check the name on the ticket")
            if len(ids) > 1:
                raise StepFailed(f"{len(ids)} projects in {self._env} are named {ref!r} (IDs {', '.join(map(str, sorted(ids)))}); pass the ID")
            report("OK", "projects", f"{ref} -> {ids[0]}")
            out.append(ids[0])
        return list(dict.fromkeys(out))

    def held(self) -> list[int]:
        """The projects the stack already holds from this environment."""
        found = self._record.load()
        if not found or not found[1]:
            return []
        env, ids = found
        if env != self._env:
            report("WARN", "stack", f"the local stack holds {env}'s framework and projects {ids}; pulling {self._env} replaces its framework, so they are not kept")
            return []
        local = self._local()
        rows, dbs = local.project_ids(), {d.lower() for d in local.databases()}
        gone = [pid for pid in ids if pid not in rows or f"for_{pid}" not in dbs]
        if gone:
            report("WARN", "stack", f"the stack record lists {gone}, but the local SQL Server has no Project row or FOR_<id> database for them; they are pulled again when requested")
        return [pid for pid in ids if pid not in gone]

    def plan(self, refs: list[str], local: bool, force: bool, resume: bool) -> Plan:
        requested = self.resolve(refs)
        if not requested:
            raise StepFailed("no project to pull: pass at least one project ID or name")
        held = self.held() if local else []
        new = list(requested) if force else [pid for pid in requested if pid not in held]
        keep = list(dict.fromkeys(requested + sorted(held)))
        pull = bool(new) or resume
        to_import = [] if resume else new
        already = [pid for pid in requested if pid not in new]
        if already:
            report("OK", "projects", f"already in the local stack from {self._env}: {already}; not imported again")
        if not pull:
            report("OK", "projects", f"every requested project is in the local stack; nothing to import or pull, the engine check lists {keep}")
        elif held and to_import:
            report("OK", "projects", f"import {to_import} beside {sorted(held)}; the framework is imported again and the pull keeps {keep}")
        return Plan(requested, keep, new, to_import, pull)


class JsonStackRecord(IStackRecord):
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self):
        if not self._path.is_file():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            return str(data["sourceEnv"]), [int(p) for p in data["projectIds"]]
        except (ValueError, KeyError, TypeError):
            report("WARN", "stack", f"{self._path} is not a stack record Kyber can read; every project is pulled")
            return None

    def save(self, source_env, project_ids):
        self._path.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
        data = {"sourceEnv": source_env, "projectIds": project_ids, "updated": datetime.now(tz=timezone.utc).isoformat(timespec="seconds")}
        self._path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class PyodbcCloudProjects(ICloudProjects):
    def __init__(self, odbc, server: str, database: str, user: str, password: str) -> None:
        self._odbc = odbc
        self._server = server
        self._conn_str = (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            f"SERVER={server};DATABASE={database};UID={odbc_value(user)};PWD={odbc_value(password)};"
            "Encrypt=yes;TrustServerCertificate=no"
        )

    def ids_named(self, name):
        try:
            conn = self._odbc.connect(self._conn_str, timeout=30)
        except self._odbc.Error as ex:
            text = str(ex)
            ip = re.search(r"IP address '([^']+)'", text)
            why = f"refuses this machine's IP {ip.group(1) if ip else ''} (40615)" if FIREWALL in text else f"can't be reached: {text.splitlines()[0][:300]}"
            raise StepFailed(f"can't look up project {name!r}: {self._server} {why}; pass project IDs instead of names") from None
        with conn:
            return [int(r[0]) for r in conn.cursor().execute("SELECT ID FROM Project WHERE Name = ?", name).fetchall()]


class PyodbcLocalStack(ILocalStack):
    def __init__(self, odbc, server: str, framework_db: str, user: str, password: str) -> None:
        self._odbc = odbc
        self._server = server
        self._framework_db = framework_db
        self._login = f"UID={odbc_value(user)};PWD={odbc_value(password)}"

    def _connect(self, db: str):
        return self._odbc.connect(
            f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={self._server};DATABASE={db};{self._login};Encrypt=no;TrustServerCertificate=yes",
            timeout=30,
        )

    def databases(self):
        with self._connect("master") as conn:
            return {r[0] for r in conn.cursor().execute("SELECT name FROM sys.databases").fetchall()}

    def project_ids(self):
        if self._framework_db not in self.databases():
            return set()
        with self._connect(self._framework_db) as conn:
            return {int(r[0]) for r in conn.cursor().execute("SELECT ID FROM Project").fetchall()}


def parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("action", choices=["plan", "record"])
    p.add_argument("--xperiflow", required=True)  # pragma: allowlist secret
    p.add_argument("--source-env", required=True)  # pragma: allowlist secret
    p.add_argument("--projects", required=True, help="comma-separated project IDs or names (record: IDs)")  # pragma: allowlist secret
    p.add_argument("--local", action="store_true", help="Kyber's import: skip projects the local stack already holds")  # pragma: allowlist secret
    p.add_argument("--force", action="store_true", help="import every requested project again (the pull's --force-export)")  # pragma: allowlist secret
    p.add_argument("--resume", action="store_true", help="the pull's --skip-import: import nothing, pull keep")  # pragma: allowlist secret
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(sys.argv[1:] if argv is None else argv)
    root = Path(args.xperiflow).resolve()
    record = JsonStackRecord(root / RECORD)
    if args.action == "record":
        ids = [int(r) for r in parse_refs(args.projects)]
        record.save(args.source_env, ids)
        report("OK", "stack", f"{root / RECORD} records {args.source_env} projects {ids}")
        return 0

    sys.path.insert(0, str(root))
    secrets: list[str] = []

    def config():
        from environment.cloud_sync.config import load_sync_config

        cfg = load_sync_config(source_env=args.source_env, repo_root=root)
        secrets.extend(p for p in (cfg.local.sql_password, getattr(cfg.cloud, "sql_password", "")) if p and len(p) >= 4)
        return cfg

    def cloud() -> ICloudProjects:
        import pyodbc

        c = config().cloud
        return PyodbcCloudProjects(pyodbc, c.sql_server, c.framework_database_schema, c.sql_user, c.sql_password)

    def local() -> ILocalStack:
        import pyodbc

        loc = config().local
        return PyodbcLocalStack(pyodbc, loc.framework_database_resource, loc.framework_database_schema, loc.sql_user, loc.sql_password)

    try:
        plan = PullPlanner(args.source_env, cloud, local, record).plan(parse_refs(args.projects), args.local, args.force, args.resume)
    except Exception as ex:  # noqa: BLE001
        text = str(ex)
        for secret in secrets:
            text = text.replace(secret, "<password not shown>")
        report("FAIL", "projects", text[:1500])
        return 1
    print(plan.as_json(), flush=True)  # pragma: allowlist secret
    return 0


if __name__ == "__main__":
    sys.exit(main())
