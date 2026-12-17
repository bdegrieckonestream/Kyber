"""Import a cloud pull's bacpacs into a local SQL Server with SQL authentication, for cloud_pull.ps1 on Linux.

xperiflow's pull imports with Windows authentication (sqlpackage's Integrated Security, then Trusted_Connection for the
dbo remap, the SIMPLE recovery switch and the DBCC CHECKDB warm-up). A Linux SQL Server in Docker takes SQL logins only,
so cloud_pull.ps1 runs this first and then the pull with --skip-import. Run it with the pull's Python. It does the
pull's own resolve-projects, acquire-bacpacs, archive and import steps, with the checkout's code wherever the code
takes a login:

- the cloud project DB names from the cloud framework's Project table, each of which must be FOR_<id> (the pull's
  --skip-import assumes that name);
- each bacpac reused from environment/cloud_sync/work/bacpacs, else today's cached copy (fetch_cached_bacpac), else
  exported (export_bacpac) with the Linux sqlpackage. It never adds a SQL firewall rule: when the cloud SQL server
  refuses this machine's IP (40615) and the bacpacs aren't on disk, it stops and names the IP and the runbook;
- each local DB that exists backed up to the SQL Server's own default backup folder and dropped. The pull's archive
  writes to <checkout>/database_backups, a path a SQL Server in a container can't see;
- each bacpac imported with sqlpackage as .env's SQL_USER (a sysadmin), ownership handed to sa, then the checkout's
  remap_datasenseprocess_user, set_simple_recovery and warm_up_database with that login in place of Trusted_Connection.

Prints one line per step in cloud_pull.ps1's format, with the time and size of each database. Never prints a password.
Exits 1 with the failed step.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

FIREWALL = "40615"
RUNBOOK = "skills/xpf-cloud-pull/references/azure-access-setup.md"


def report(level: str, what: str, detail: str) -> None:
    print(f"{level:<4}  {what:<16} {detail}", flush=True)


def odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


def mb(path: Path) -> str:
    return f"{path.stat().st_size / 1_048_576:,.1f} MB"


class StepFailed(RuntimeError):
    """A step failed; the message is safe to print."""


class CloudUnreachable(StepFailed):
    def __init__(self, message: str, firewall: bool) -> None:
        super().__init__(message)
        self.firewall = firewall


class SqlAuthOdbc:
    """Stands in for the pyodbc module inside xperiflow's bacpac_export_import, so its Trusted_Connection helpers log in
    with a SQL login instead."""

    def __init__(self, odbc, user: str, password: str) -> None:
        self._odbc = odbc
        self._login = f"UID={odbc_value(user)};PWD={odbc_value(password)}"

    def rewrite(self, conn_str: str) -> str:
        return re.sub(r"(?i)Trusted_Connection\s*=\s*yes", lambda _: self._login, conn_str)

    def connect(self, conn_str: str, *args, **kwargs):
        return self._odbc.connect(self.rewrite(conn_str), *args, **kwargs)

    def __getattr__(self, name: str):
        return getattr(self._odbc, name)


@contextmanager
def module_attribute(module, name: str, value) -> Iterator[None]:
    old = getattr(module, name)
    setattr(module, name, value)
    try:
        yield
    finally:
        setattr(module, name, old)


class ICloudCatalog(ABC):
    @abstractmethod
    def project_schemas(self, project_ids: list[int]) -> dict[int, str]:
        """DatabaseSchema per project ID; raises CloudUnreachable or StepFailed."""


class IBacpacSource(ABC):
    @abstractmethod
    def acquire(self, cloud_db: str, target: Path, force_export: bool) -> str:
        """Put cloud_db's bacpac at target; returns where it came from."""


class ILocalServer(ABC):
    @abstractmethod
    def check_admin(self) -> None: ...

    @abstractmethod
    def archive_and_drop(self, db: str) -> str | None:
        """Back up and drop db when it exists; returns the backup path."""

    @abstractmethod
    def import_bacpac(self, bacpac: Path, db: str) -> None: ...

    @abstractmethod
    def settle(self, db: str) -> None:
        """Hand ownership to sa, then remap the app user, switch to SIMPLE recovery and warm up."""


@dataclass(frozen=True)
class Options:
    project_ids: list[int]
    skip_shared_dbs: bool = False
    skip_datasources: bool = False
    force_export: bool = False
    import_parallelism: int = 3
    dry_run: bool = False


@dataclass(frozen=True)
class Names:
    cloud_framework: str
    cloud_datasources: str
    local_framework: str
    local_datasources: str


class LinuxImport:
    """The pull's resolve-projects, acquire-bacpacs, archive and import steps, over SQL authentication."""

    def __init__(
        self,
        names: Names,
        catalog: ICloudCatalog,
        source: IBacpacSource,
        server: ILocalServer,
        work_dir: Path,
    ) -> None:
        self._names = names
        self._catalog = catalog
        self._source = source
        self._server = server
        self._work_dir = work_dir

    def run(self, opts: Options) -> None:
        shared = self._shared_pairs(opts)
        assumed = [(f"FOR_{pid}", f"FOR_{pid}") for pid in opts.project_ids]
        if opts.dry_run:
            for cloud_db, local_db in shared + assumed:
                report("OK", "plan", f"would acquire {cloud_db}.bacpac, back up and drop [{local_db}] if it exists, import it with SQL authentication, then remap, SIMPLE and warm-up")
            return
        self._server.check_admin()
        plan = shared + self._resolve_projects(opts, shared, assumed)
        bacpacs = self._acquire(plan, opts.force_export)
        for _, local_db in plan:
            backup = self._server.archive_and_drop(local_db)
            if backup:
                report("OK", "archive", f"[{local_db}] backed up to {backup} on the SQL Server, then dropped")
        self._import_all(bacpacs, opts.import_parallelism)

    def _shared_pairs(self, opts: Options) -> list[tuple[str, str]]:
        if opts.skip_shared_dbs:
            return []
        pairs = [(self._names.cloud_framework, self._names.local_framework)]
        if not opts.skip_datasources:
            pairs.append((self._names.cloud_datasources, self._names.local_datasources))
        return pairs

    def _resolve_projects(self, opts: Options, shared, assumed) -> list[tuple[str, str]]:
        try:
            schemas = self._catalog.project_schemas(opts.project_ids)
        except CloudUnreachable as ex:
            if not opts.force_export and all(self._bacpac(c).exists() for c, _ in shared + assumed):
                report("WARN", "resolve-projects", f"{ex}; every bacpac is already in {self._work_dir}, so they are reused and each project DB is taken as FOR_<id>")
                return assumed
            if ex.firewall:
                raise StepFailed(
                    f"{ex}. Kyber never adds a SQL firewall rule. The server allows Cursor's allowlisted anyrun blocks; an environment "
                    f"with restricted egress leaves through NAT IPs outside them. Run from an environment whose egress is inside the "
                    f"blocks, or put the bacpacs in {self._work_dir} (runbook: {RUNBOOK})"
                ) from None
            raise
        wrong = {pid: s for pid, s in schemas.items() if s != f"FOR_{pid}"}
        if wrong:
            raise StepFailed(f"project DBs not named FOR_<id>: {wrong}; the pull's --skip-import step assumes FOR_<id>, so pull these on Windows")
        report("OK", "resolve-projects", ", ".join(f"{pid} -> {s}" for pid, s in schemas.items()))
        return [(s, s) for s in schemas.values()]

    def _bacpac(self, cloud_db: str) -> Path:
        return self._work_dir / f"{cloud_db}.bacpac"

    def _acquire(self, plan: list[tuple[str, str]], force_export: bool) -> list[tuple[str, Path]]:
        out = []
        for cloud_db, local_db in plan:
            target = self._bacpac(cloud_db)
            started = time.monotonic()
            how = self._source.acquire(cloud_db, target, force_export)
            report("OK", "bacpac", f"{cloud_db}: {how}, {mb(target)} in {time.monotonic() - started:.0f}s")
            out.append((local_db, target))
        return out

    def _import_all(self, bacpacs: list[tuple[str, Path]], parallelism: int) -> None:
        errors: list[str] = []
        with ThreadPoolExecutor(max_workers=max(1, parallelism)) as pool:
            futures = {pool.submit(self._import_one, bacpac, db): db for db, bacpac in bacpacs}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as ex:  # noqa: BLE001
                    errors.append(f"[{futures[future]}]: {ex}")
        if errors:
            raise StepFailed("import failed for " + "; ".join(errors))

    def _import_one(self, bacpac: Path, db: str) -> None:
        started = time.monotonic()
        self._server.import_bacpac(bacpac, db)
        imported = time.monotonic() - started
        self._server.settle(db)
        report("OK", "import", f"[{db}] from {mb(bacpac)} in {imported:.0f}s, then sa owner, remap, SIMPLE and warm-up in {time.monotonic() - started - imported:.0f}s")


class PyodbcCloudCatalog(ICloudCatalog):
    def __init__(self, odbc, server: str, database: str, user: str, password: str) -> None:
        self._odbc = odbc
        self._conn_str = (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            f"SERVER={server};DATABASE={database};UID={odbc_value(user)};PWD={odbc_value(password)};"
            "Encrypt=yes;TrustServerCertificate=no"
        )
        self._server = server

    def project_schemas(self, project_ids: list[int]) -> dict[int, str]:
        try:
            conn = self._odbc.connect(self._conn_str, timeout=30)
        except self._odbc.Error as ex:
            text = str(ex)
            if FIREWALL in text:
                ip = re.search(r"IP address '([^']+)'", text)
                raise CloudUnreachable(f"{self._server} refuses this machine's IP {ip.group(1) if ip else ''} (40615)", firewall=True) from None
            raise CloudUnreachable(f"can't reach {self._server}: {text.splitlines()[0][:300]}", firewall=False) from None
        with conn:
            out = {}
            for pid in project_ids:
                row = conn.cursor().execute("SELECT DatabaseSchema FROM Project WHERE ID = ?", pid).fetchone()
                if not row:
                    raise StepFailed(f"project {pid} is not in the cloud framework DB")
                out[pid] = row[0]
            return out


class XperiflowBacpacSource(IBacpacSource):
    """The pull's own cache-or-export, with the Linux sqlpackage."""

    def __init__(self, cloud, sqlpackage: Path, export_bacpac, fetch_cached_bacpac, upload_cached_bacpac) -> None:
        self._cloud = cloud
        self._sqlpackage = sqlpackage
        self._export = export_bacpac
        self._fetch = fetch_cached_bacpac
        self._upload = upload_cached_bacpac

    def acquire(self, cloud_db: str, target: Path, force_export: bool) -> str:
        if not force_export and target.exists() and target.stat().st_size > 0:
            return "reused the local bacpac"
        if not force_export and self._fetch(cloud_storage_account=self._cloud.storage_account_name, db_name=cloud_db, target_path=target):
            return "today's cached bacpac"
        self._export(
            sqlpackage_path=self._sqlpackage,
            server=self._cloud.sql_server,
            database=cloud_db,
            user=self._cloud.sql_user,
            password=self._cloud.sql_password,
            target_file=target,
        )
        self._upload(cloud_storage_account=self._cloud.storage_account_name, db_name=cloud_db, bacpac_path=target)
        return "exported"


class SqlServerLocal(ILocalServer):
    def __init__(self, odbc, server: str, user: str, password: str, sqlpackage: Path, xperiflow_import) -> None:
        self._odbc = odbc
        self._server = server
        self._user = user
        self._password = password
        self._sqlpackage = sqlpackage
        self._xpf = xperiflow_import
        self._stamp = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _master(self):
        return self._odbc.connect(
            f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={self._server};DATABASE=master;"
            f"UID={odbc_value(self._user)};PWD={odbc_value(self._password)};Encrypt=no;TrustServerCertificate=yes",
            autocommit=True,
            timeout=30,
        )

    def check_admin(self) -> None:
        try:
            with self._master() as conn:
                admin = conn.cursor().execute("SELECT IS_SRVROLEMEMBER('sysadmin')").fetchone()[0]
        except self._odbc.Error as ex:
            raise StepFailed(f"{self._server} refuses .env's SQL_USER {self._user}: {str(ex).splitlines()[0][:300]}") from None
        if admin != 1:
            raise StepFailed(f".env's SQL_USER {self._user} is not a sysadmin on {self._server}; the import creates databases and remaps users (xperiflow's Docker stack uses sa)")

    def archive_and_drop(self, db: str) -> str | None:
        with self._master() as conn:
            cur = conn.cursor()
            if not cur.execute("SELECT 1 FROM sys.databases WHERE name = ?", db).fetchone():
                return None
            folder = str(cur.execute("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))").fetchone()[0] or "").rstrip("/\\")
            sep = "\\" if "\\" in folder else "/"
            path = f"{folder}{sep}{db}_kyber_{self._stamp}.bak"
            cur.execute(f"BACKUP DATABASE [{db}] TO DISK = ? WITH COPY_ONLY, COMPRESSION, FORMAT, INIT", path)
            while cur.nextset():
                pass
            cur.execute(f"ALTER DATABASE [{db}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            cur.execute(f"DROP DATABASE [{db}]")
            return path

    def import_bacpac(self, bacpac: Path, db: str) -> None:
        cmd = [
            str(self._sqlpackage),
            "/a:Import",
            f"/sf:{bacpac}",
            f"/tcs:Server={self._server};Database={db};User Id={self._user};Password={self._password};Encrypt=False;TrustServerCertificate=True",
            "/p:DatabaseEdition=Basic",
            "/p:CommandTimeout=0",
            "/p:RebuildIndexesOfflineForDataPhase=True",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            said = (proc.stdout + proc.stderr).replace(self._password, "<password not shown>").strip().splitlines()
            # sqlpackage ends with the failing script; its "Error SQL..." lines name the cause.
            errors = [line.strip() for line in said if line.lstrip().startswith("Error SQL")]
            raise StepFailed(f"sqlpackage Import exited {proc.returncode}: {' | '.join(errors[:2] or said[-3:])[:600]}")

    def settle(self, db: str) -> None:
        with self._master() as conn:
            conn.cursor().execute(f"ALTER AUTHORIZATION ON DATABASE::[{db}] TO [sa]")
        self._xpf.remap_datasenseprocess_user(server=self._server, db_name=db)
        self._xpf.set_simple_recovery(server=self._server, db_name=db)
        self._xpf.warm_up_database(server=self._server, db_name=db)


def parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--xperiflow", required=True)
    p.add_argument("--source-env", required=True)
    p.add_argument("--project-ids", required=True)
    p.add_argument("--sqlpackage", required=True)
    p.add_argument("--skip-shared-dbs", action="store_true")
    p.add_argument("--skip-datasources", action="store_true")
    p.add_argument("--force-export", action="store_true")
    p.add_argument("--import-parallelism", type=int, default=3)
    p.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(sys.argv[1:] if argv is None else argv)
    root = Path(args.xperiflow).resolve()
    sys.path.insert(0, str(root))
    from environment.cloud_sync.config import load_sync_config

    cfg = load_sync_config(source_env=args.source_env, repo_root=root)
    opts = Options(
        project_ids=list(dict.fromkeys(int(p) for p in args.project_ids.split(",") if p.strip())),
        skip_shared_dbs=args.skip_shared_dbs,
        skip_datasources=args.skip_datasources,
        force_export=args.force_export,
        import_parallelism=args.import_parallelism,
        dry_run=args.dry_run,
    )
    names = Names(
        cloud_framework=cfg.cloud.framework_database_schema,
        cloud_datasources=cfg.cloud.datasources_database_schema,
        local_framework=cfg.local.framework_database_schema,
        local_datasources=cfg.local.datasources_database_schema,
    )
    work_dir = root / "environment" / "cloud_sync" / "work" / "bacpacs"
    work_dir.mkdir(parents=True, exist_ok=True)
    if opts.dry_run:
        LinuxImport(names, None, None, None, work_dir).run(opts)  # type: ignore[arg-type]
        return 0

    import pyodbc
    from environment.cloud_sync import bacpac_export_import as xpf_import
    from environment.cloud_sync.bacpac_cache import fetch_cached_bacpac, upload_cached_bacpac

    sqlpackage = Path(args.sqlpackage)
    local = cfg.local
    job = LinuxImport(
        names,
        PyodbcCloudCatalog(pyodbc, cfg.cloud.sql_server, cfg.cloud.framework_database_schema, cfg.cloud.sql_user, cfg.cloud.sql_password),
        XperiflowBacpacSource(cfg.cloud, sqlpackage, xpf_import.export_bacpac, fetch_cached_bacpac, upload_cached_bacpac),
        SqlServerLocal(pyodbc, local.framework_database_resource, local.sql_user, local.sql_password, sqlpackage, xpf_import),
        work_dir,
    )
    started = time.monotonic()
    try:
        with module_attribute(xpf_import, "pyodbc", SqlAuthOdbc(pyodbc, local.sql_user, local.sql_password)):
            job.run(opts)
    except Exception as ex:  # noqa: BLE001
        text = str(ex).replace(local.sql_password, "<password not shown>").replace(cfg.cloud.sql_password, "<password not shown>")
        report("FAIL", "import", text[:1500])
        return 1
    report("OK", "import", f"done in {time.monotonic() - started:.0f}s; the pull runs next with --skip-import")
    return 0


if __name__ == "__main__":
    sys.exit(main())
