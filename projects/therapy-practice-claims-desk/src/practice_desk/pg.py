"""A private PostgreSQL cluster inside the process tree, plus a small query helper that records a span per statement."""
from __future__ import annotations

import contextlib
import glob
import os
import shutil
import subprocess
import time
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import trace


def bindir() -> Path:
    env = os.environ.get("PG_BIN")
    if env:
        return Path(env)
    found = shutil.which("initdb")
    if found:
        return Path(found).parent
    versions = sorted(glob.glob("/usr/lib/postgresql/*/bin"), key=lambda p: int(p.split("/")[-2]))
    if not versions:
        raise RuntimeError("PostgreSQL server binaries not found (set PG_BIN)")
    return Path(versions[-1])


class Cluster:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.bin = bindir()
        self.data = self.root / "data"

    def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if (self.data / "PG_VERSION").exists():
            self.stop()
        shutil.rmtree(self.data, ignore_errors=True)
        subprocess.run([self.bin / "initdb", "-D", self.data, "-U", "demo", "--auth=trust", "-E", "UTF8", "--locale=C",
                        "--wal-segsize=1"], check=True, capture_output=True)
        opts = (f"-k {self.root} -c listen_addresses= -c fsync=off -c synchronous_commit=off -c full_page_writes=off "
                "-c shared_buffers=96MB -c work_mem=8MB -c max_connections=30 -c min_wal_size=8MB -c max_wal_size=48MB "
                "-c max_parallel_workers_per_gather=0 -c jit=off -c random_page_cost=1.1 -c log_min_messages=warning")
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-o", opts, "-l", self.root / "pg.log", "-w", "start"],
                       check=True, capture_output=True)

    def stop(self) -> None:
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-m", "immediate", "stop"], capture_output=True)

    def dsn(self) -> str:
        return f"host={self.root} user=demo dbname=postgres"


class Db:
    """Autocommit pool. Every statement becomes a span on the current request trace."""

    def __init__(self, dsn: str):
        self.pool = ConnectionPool(dsn, min_size=2, max_size=12, kwargs={"autocommit": True, "row_factory": dict_row}, open=True)

    def close(self) -> None:
        self.pool.close()

    @contextlib.contextmanager
    def conn(self):
        with self.pool.connection() as c:
            yield Session(c)

    @contextlib.contextmanager
    def tx(self):
        with self.pool.connection() as c, c.transaction():
            yield Session(c)

    def rows(self, sql: str, *params):
        with self.conn() as s:
            return s.rows(sql, *params)

    def one(self, sql: str, *params):
        with self.conn() as s:
            return s.one(sql, *params)

    def exec(self, sql: str, *params) -> int:
        with self.conn() as s:
            return s.exec(sql, *params)


class Session:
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
            err = str(e).strip().splitlines()[0]
            raise
        finally:
            trace.add("sql", " ".join(sql.split())[:260], (time.perf_counter() - t0) * 1000, error=err, params=[str(x)[:40] for x in params or ()])

    def rows(self, sql: str, *params):
        return self._run(sql, params, "all")

    def one(self, sql: str, *params):
        return self._run(sql, params, "one")

    def exec(self, sql: str, *params) -> int:
        return self._run(sql, params, "exec")
