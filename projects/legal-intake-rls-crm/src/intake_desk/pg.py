"""A private PostgreSQL cluster inside the process tree, an admin pool (owner) and an application pool (RLS applies)."""
from __future__ import annotations

import contextlib
import glob
import hashlib
import os
import shutil
import subprocess
import time
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import trace


def bindir() -> Path:
    env = os.environ.get("PG_BIN")
    if env and Path(env).is_dir():
        return Path(env)
    found = shutil.which("initdb")
    if found:
        return Path(found).parent
    versions = sorted(glob.glob("/usr/lib/postgresql/*/bin"), key=lambda p: int(p.split("/")[-2]))
    if not versions:
        raise RuntimeError("PostgreSQL server binaries not found (set PG_BIN)")
    return Path(versions[-1])


def has_binaries() -> bool:
    try:
        bindir()
        return True
    except RuntimeError:
        return False


def available() -> bool:
    return has_binaries() or bool(os.environ.get("DATABASE_URL"))


APP_PASSWORD = "app-user-local"


class Cluster:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.ext: dict | None = None
        if not has_binaries() and os.environ.get("DATABASE_URL"):
            self.ext = conninfo_to_dict(os.environ["DATABASE_URL"])
        self.bin = None if self.ext else bindir()
        self.data = self.root / "data"

    def start(self) -> None:
        if self.ext:
            with psycopg.connect(self.dsn(self.ext["user"]), autocommit=True) as c:
                c.execute("drop schema if exists public cascade")
                c.execute("drop schema if exists app cascade")
                c.execute("create schema public")
            return
        self.root.mkdir(parents=True, exist_ok=True)
        if (self.data / "PG_VERSION").exists():
            self.stop()
        shutil.rmtree(self.data, ignore_errors=True)
        subprocess.run([self.bin / "initdb", "-D", self.data, "-U", "demo", "--auth=trust", "-E", "UTF8",
                        "--locale=C", "--wal-segsize=1"], check=True, capture_output=True)
        opts = (f"-k {self.root} -c listen_addresses= -c fsync=off -c synchronous_commit=off "
                "-c full_page_writes=off -c shared_buffers=128MB -c work_mem=8MB -c max_connections=40 "
                "-c min_wal_size=16MB -c max_wal_size=96MB -c max_parallel_workers_per_gather=0 -c jit=off "
                "-c random_page_cost=1.1 -c log_min_messages=warning")
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-o", opts, "-l", self.root / "pg.log", "-w", "start"],
                       check=True, capture_output=True)

    def stop(self) -> None:
        if self.ext:
            return
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-m", "immediate", "stop"], capture_output=True)

    def dsn(self, user: str) -> str:
        if self.ext:
            e = self.ext
            pw = e.get("password", "") if user == e["user"] else APP_PASSWORD
            return f"host={e['host']} port={e.get('port', 5432)} user={user} password={pw} dbname={e['dbname']}"
        return f"host={self.root} user={user} dbname=postgres"

    def version(self) -> str:
        if self.ext:
            with psycopg.connect(self.dsn(self.ext["user"])) as c:
                return "PostgreSQL " + c.execute("show server_version").fetchone()[0].split()[0]
        out = subprocess.run([self.bin / "postgres", "--version"], capture_output=True, text=True).stdout
        return out.strip().replace("postgres (PostgreSQL) ", "PostgreSQL ")


class Session:
    """One connection. Every statement becomes a span on the current request trace."""

    def __init__(self, c: psycopg.Connection):
        self.c = c

    def _run(self, sql: str, params, fetch: str):
        t0 = time.perf_counter()
        err = None
        try:
            cur = self.c.execute(sql, params or None)
            if fetch == "all":
                return cur.fetchall()
            if fetch == "one":
                return cur.fetchone()
            return cur.rowcount
        except psycopg.Error as e:
            err = f"{getattr(e.diag, 'sqlstate', '') or ''} {str(e).strip().splitlines()[0]}".strip()
            raise
        finally:
            trace.add("sql", " ".join(sql.split())[:300], (time.perf_counter() - t0) * 1000, error=err)

    def rows(self, sql: str, *params):
        return self._run(sql, params, "all")

    def one(self, sql: str, *params):
        return self._run(sql, params, "one")

    def exec(self, sql: str, *params) -> int:
        return self._run(sql, params, "exec")


class Db:
    def __init__(self, cluster: Cluster):
        self.cluster = cluster
        kw = {"autocommit": True, "row_factory": dict_row}
        self.admin = ConnectionPool(cluster.dsn(cluster.ext["user"] if cluster.ext else "demo"), min_size=1, max_size=4, kwargs=kw, open=True)
        self.app: ConnectionPool | None = None
        self.secret = ""

    def open_app_pool(self) -> None:
        if self.cluster.ext:
            self.admin_exec(f"alter role app_user password '{APP_PASSWORD}'")
        kw = {"autocommit": True, "row_factory": dict_row}
        self.app = ConnectionPool(self.cluster.dsn("app_user"), min_size=2, max_size=10, kwargs=kw, open=True)
        row = self.admin_rows("select v from app.secret where k = 'token'")
        self.secret = row[0]["v"]

    def close(self) -> None:
        self.admin.close()
        if self.app:
            self.app.close()

    def token(self, uid: str) -> str:
        sig = hashlib.sha256(f"{self.secret}.{uid}".encode()).hexdigest()
        return f"{uid}.{sig}"

    @contextlib.contextmanager
    def admin_conn(self):
        with self.admin.connection() as c:
            yield Session(c)

    def admin_rows(self, sql: str, *params):
        with self.admin_conn() as s:
            return s.rows(sql, *params)

    def admin_exec(self, sql: str, *params) -> int:
        with self.admin_conn() as s:
            return s.exec(sql, *params)

    @contextlib.contextmanager
    def as_user(self, uid: str | None, read_only: bool = False, timeout_ms: int = 8000, token: str | None = None):
        """A transaction on the application role with the signed identity set for this transaction only."""
        assert self.app is not None
        with self.app.connection() as c, c.transaction():
            s = Session(c)
            c.execute("select set_config('statement_timeout', %s, true)", (str(timeout_ms),))
            if read_only:
                c.execute("set transaction read only")
            tok = token if token is not None else (self.token(uid) if uid else "")
            c.execute("select set_config('app.token', %s, true)", (tok,))
            yield s
