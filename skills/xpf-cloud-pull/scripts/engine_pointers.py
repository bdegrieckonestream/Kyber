"""Point the pulled projects at the SQL Server the engine reaches, for cloud_pull.ps1 on Linux after the pull.

The pull runs on the host and writes .env's SQL server (the Docker SQL Server's published port, such as
localhost,14330) into the framework's Project.DatabaseResource and into each project's SqlServerDataSource inputs.
xperiflow's Docker stack runs the engine inside the Docker network, where that name is the engine's own container,
so every project-DB read fails with HYT00 (login timeout) after 120 s. When the checkout has the stack's
container.env and its FRAMEWORK_DATABASE_RESOURCE differs from .env's, this sets each pulled project's
Project.DatabaseResource to it, and replaces .env's DATASOURCES_DATABASE_RESOURCE with container.env's in the
project's DataSourceConnection contexts. Idempotent; connects with .env's login. Run with the pull's Python. Prints
one line per step in cloud_pull.ps1's format and never a password. Exits 1 with the failed step.
"""

from __future__ import annotations

import argparse
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

ENGINE_ENV = "container.env"


def report(level: str, what: str, detail: str) -> None:
    print(f"{level:<4}  {what:<16} {detail}", flush=True)  # pragma: allowlist secret


def odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


@dataclass(frozen=True)  # pragma: allowlist secret
class Target:
    framework_resource: str
    datasources_resource: str


class IPointerStore(ABC):
    @abstractmethod
    def project_resources(self, project_ids: list[int]) -> dict[int, str]:
        """Project.DatabaseResource per pulled project ID that has a row."""

    @abstractmethod
    def set_project_resource(self, project_ids: list[int], resource: str) -> None: ...

    @abstractmethod
    def replace_in_connections(self, project_db: str, old: str, new: str) -> None:
        """REPLACE old with new in the project DB's DataSourceConnection contexts."""


class EnginePointers:
    def __init__(self, store: IPointerStore) -> None:
        self._store = store

    def run(self, project_ids: list[int], host: Target, engine: Target) -> None:
        before = self._store.project_resources(project_ids)
        missing = [pid for pid in project_ids if pid not in before]
        if missing:
            report("WARN", "engine pointers", f"no framework Project row for {missing}; left as they are")
        if before and engine.framework_resource != host.framework_resource:
            self._store.set_project_resource(list(before), engine.framework_resource)
            report("OK", "engine pointers", ", ".join(f"project {pid}: {old} -> {engine.framework_resource}" for pid, old in before.items()))
        if engine.datasources_resource != host.datasources_resource:
            for pid in before:
                self._store.replace_in_connections(f"FOR_{pid}", host.datasources_resource, engine.datasources_resource)
            report("OK", "engine pointers", f"FOR_<id> SqlServerDataSource inputs: {host.datasources_resource} -> {engine.datasources_resource}")


class PyodbcPointerStore(IPointerStore):
    def __init__(self, odbc, server: str, framework_db: str, user: str, password: str) -> None:
        self._odbc = odbc
        self._server = server
        self._framework_db = framework_db
        self._login = f"UID={odbc_value(user)};PWD={odbc_value(password)}"

    def _connect(self, db: str):
        return self._odbc.connect(
            f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={self._server};DATABASE={db};{self._login};Encrypt=no;TrustServerCertificate=yes",
            autocommit=True,  # pragma: allowlist secret
            timeout=30,
        )

    def project_resources(self, project_ids: list[int]) -> dict[int, str]:
        marks = ",".join("?" * len(project_ids))
        with self._connect(self._framework_db) as conn:
            rows = conn.cursor().execute(f"SELECT ID, DatabaseResource FROM Project WHERE ID IN ({marks})", *project_ids).fetchall()
        return {int(r[0]): r[1] for r in rows}

    def set_project_resource(self, project_ids: list[int], resource: str) -> None:
        marks = ",".join("?" * len(project_ids))
        with self._connect(self._framework_db) as conn:
            conn.cursor().execute(f"UPDATE Project SET DatabaseResource = ? WHERE ID IN ({marks})", resource, *project_ids)

    def replace_in_connections(self, project_db: str, old: str, new: str) -> None:
        with self._connect(project_db) as conn:
            cur = conn.cursor()
            for column in ("InputConnectionContext", "OutputConnectionContext"):
                cur.execute(f"UPDATE DataSourceConnection SET {column} = REPLACE(CAST({column} AS NVARCHAR(MAX)), ?, ?)", old, new)


def env_values(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        key, sep, val = raw.strip().partition("=")
        if not sep or key.startswith("#"):
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        out[key.strip()] = val
    return out


def engine_target(values: dict[str, str]) -> Target | None:
    framework = values.get("FRAMEWORK_DATABASE_RESOURCE", "").strip()
    if not framework:
        return None
    return Target(framework, values.get("DATASOURCES_DATABASE_RESOURCE", "").strip() or framework)


def parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--xperiflow", required=True)  # pragma: allowlist secret
    p.add_argument("--source-env", required=True)  # pragma: allowlist secret
    p.add_argument("--project-ids", required=True)  # pragma: allowlist secret
    p.add_argument("--engine-env", help=f"the engine's env file; default <xperiflow>/{ENGINE_ENV}")
    p.add_argument("--dry-run", action="store_true")  # pragma: allowlist secret
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(sys.argv[1:] if argv is None else argv)
    root = Path(args.xperiflow).resolve()
    engine_env = Path(args.engine_env) if args.engine_env else root / ENGINE_ENV
    if not engine_env.is_file():
        report("OK", "engine pointers", f"no {engine_env.name}; the projects keep .env's SQL server")
        return 0
    sys.path.insert(0, str(root))
    from environment.cloud_sync.config import load_sync_config

    engine = engine_target(env_values(engine_env))
    if engine is None:
        report("OK", "engine pointers", f"{engine_env.name} sets no FRAMEWORK_DATABASE_RESOURCE; the projects keep .env's SQL server")
        return 0
    local = load_sync_config(source_env=args.source_env, repo_root=root).local
    host = Target(local.framework_database_resource, local.datasources_database_resource)
    if engine == host:
        report("OK", "engine pointers", f"{engine_env.name} and .env name the same SQL server; nothing to change")
        return 0
    project_ids = list(dict.fromkeys(int(p) for p in args.project_ids.split(",") if p.strip()))
    if args.dry_run:
        report("OK", "engine pointers", f"would point projects {project_ids} at {engine.framework_resource}, the SQL server in {engine_env.name}")
        return 0
    import pyodbc

    try:
        EnginePointers(PyodbcPointerStore(pyodbc, host.framework_resource, local.framework_database_schema, local.sql_user, local.sql_password)).run(project_ids, host, engine)
    except Exception as ex:  # noqa: BLE001
        report("FAIL", "engine pointers", str(ex).replace(local.sql_password, "<password not shown>")[:1500])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
