"""A private Postgres cluster inside the container, with logical decoding switched on."""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def bindir() -> Path | None:
    found = shutil.which("initdb")
    if found:
        return Path(found).parent
    versions = sorted(glob.glob("/usr/lib/postgresql/*/bin"), key=lambda p: int(p.split("/")[-2]))
    return Path(versions[-1]) if versions else None


class Cluster:
    def __init__(self, root: Path):
        self.root = root
        self.bin = bindir()
        if self.bin is None:
            raise RuntimeError("Postgres server binaries not found")
        self.data = root / "data"
        self.sock = root

    def start(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        if (self.data / "PG_VERSION").exists():
            self.stop()
        shutil.rmtree(self.data, ignore_errors=True)
        subprocess.run([self.bin / "initdb", "-D", self.data, "-U", "demo", "--auth=trust",
                        "-E", "UTF8", "--locale=C", "--wal-segsize=1"],
                       check=True, capture_output=True)
        opts = (f"-k {self.sock} -c listen_addresses= -c wal_level=logical -c fsync=off "
                "-c shared_buffers=16MB -c max_connections=10 -c min_wal_size=4MB "
                "-c max_wal_size=32MB")
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-o", opts, "-l",
                        self.root / "pg.log", "-w", "start"], check=True, capture_output=True)

    def stop(self) -> None:
        subprocess.run([self.bin / "pg_ctl", "-D", self.data, "-m", "immediate", "stop"],
                       capture_output=True, env=os.environ)

    def connect(self) -> psycopg.Connection:
        return psycopg.connect(f"host={self.sock} user=demo dbname=postgres", autocommit=True,
                               row_factory=dict_row)
