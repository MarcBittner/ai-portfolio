"""Two real MariaDB servers on loopback: `onprem` (today) and `cloud` (stands in for RDS)."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import pymysql

PORTS = {"onprem": 33061, "cloud": 33062}
# Loopback only, inside one container: these are fixture passwords, not secrets.
APP = ("app", "app-fixture")
REPL = ("repl", "repl-fixture")
ADMIN = ("admin", "admin-fixture")
DB = "supporters"


def available() -> bool:
    return bool(shutil.which("mariadbd") and shutil.which("mariadb-install-db"))


class Servers:
    def __init__(self, root: str | None = None):
        self.root = Path(root or os.environ.get("DB_DIR") or tempfile.mkdtemp(prefix="rehearsal-"))
        self.procs: list[subprocess.Popen] = []

    def sock(self, name: str) -> str:
        # A unix socket path is limited to about 100 bytes, so it cannot follow an arbitrary DB_DIR.
        return f"/tmp/rehearsal-{PORTS[name]}.sock"

    def start(self) -> None:
        for sid, name in enumerate(PORTS, start=1):
            data = self.root / name
            shutil.rmtree(data, ignore_errors=True)
            data.mkdir(parents=True)
            subprocess.run(["mariadb-install-db", "--no-defaults", f"--datadir={data}",
                            "--auth-root-authentication-method=normal"], check=True, capture_output=True)
            log = open(self.root / f"{name}.log", "wb")  # noqa: SIM115 - lives as long as the server
            self.procs.append(subprocess.Popen(
                ["mariadbd", "--no-defaults", f"--datadir={data}", f"--socket={self.sock(name)}", f"--port={PORTS[name]}",
                 "--bind-address=127.0.0.1", f"--server-id={sid}", f"--log-bin={data}/binlog", "--binlog-format=ROW",
                 "--log-slave-updates", "--performance-schema=OFF", "--innodb-buffer-pool-size=16M",
                 "--innodb-log-file-size=8M", "--key-buffer-size=1M", "--aria-pagecache-buffer-size=1M",
                 "--max-connections=20", "--skip-name-resolve"], stdout=log, stderr=log))
        for name in PORTS:
            self._wait(name)
            with self.root_conn(name) as c, c.cursor() as q:
                q.execute("SET SESSION sql_log_bin=0")
                for user, pw in (APP, REPL, ADMIN):
                    q.execute(f"CREATE USER '{user}'@'127.0.0.1' IDENTIFIED BY '{pw}'")
                q.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {DB}.* TO '{APP[0]}'@'127.0.0.1'")
                q.execute(f"GRANT REPLICATION SLAVE ON *.* TO '{REPL[0]}'@'127.0.0.1'")
                q.execute(f"GRANT ALL ON *.* TO '{ADMIN[0]}'@'127.0.0.1'")

    def _wait(self, name: str) -> None:
        deadline = time.time() + 60
        while True:
            try:
                self.root_conn(name).close()
                return
            except pymysql.err.OperationalError:
                if time.time() > deadline:
                    raise
                time.sleep(0.2)

    def root_conn(self, name: str) -> pymysql.Connection:
        return pymysql.connect(unix_socket=self.sock(name), user="root", autocommit=True)

    def conn(self, name: str, who: tuple[str, str]) -> pymysql.Connection:
        return pymysql.connect(host="127.0.0.1", port=PORTS[name], user=who[0], password=who[1], database=DB,
                               autocommit=True, connect_timeout=3, read_timeout=15)

    def sql(self, name: str, *statements: str) -> list[tuple]:
        """Run statements as root and return the rows of the last one."""
        with self.root_conn(name) as c, c.cursor() as q:
            rows: list[tuple] = []
            for s in statements:
                q.execute(s)
                rows = list(q.fetchall())
            return rows

    def one(self, name: str, statement: str):
        return self.sql(name, statement)[0][0]

    def copy(self) -> tuple[str, int]:
        """Consistent dump of onprem into cloud. Returns the GTID position the dump was taken at and its size."""
        dump = subprocess.run(
            ["mariadb-dump", "--no-defaults", f"--socket={self.sock('onprem')}", "-uroot", "--single-transaction",
             "--master-data=2", "--gtid", "--triggers", "--databases", DB], check=True, capture_output=True).stdout
        pos = next(line for line in dump.decode().splitlines() if "gtid_slave_pos" in line).split("'")[1]
        subprocess.run(["mariadb", "--no-defaults", f"--socket={self.sock('cloud')}", "-uroot"], check=True,
                       input=b"SET SESSION sql_log_bin=0;\n" + dump, capture_output=True)
        return pos, len(dump)

    def reset(self) -> None:
        for name in PORTS:
            self.sql(name, "STOP SLAVE", "RESET SLAVE ALL", "SET GLOBAL read_only=0")
        for name in PORTS:
            self.sql(name, "SET SESSION sql_log_bin=0", f"DROP DATABASE IF EXISTS {DB}")
            self.sql(name, "RESET MASTER")
            self.sql(name, "SET GLOBAL gtid_slave_pos=''")

    def stop(self) -> None:
        for p in self.procs:
            p.terminate()
        for p in self.procs:
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        self.procs = []
