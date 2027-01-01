"""The real processes of the made-up shop: two MariaDB servers, the binary log copy, two
application servers and Nginx, all under one state folder."""

import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pymysql

DB_PORTS = {"db-a": 3311, "db-b": 3312, "db-c": 3313}
APP_PORTS = {"app-1": 9001, "app-2": 9002}
TLS_PORT = 8443


def find_binary(name):
    return shutil.which(name) or shutil.which(name, path="/usr/sbin:/usr/local/sbin")


def run(*args, **kwargs):
    done = subprocess.run(args, check=False, capture_output=True, text=True, timeout=60, **kwargs)
    if done.returncode:
        raise RuntimeError(f"{args[0]} failed: {done.stderr.strip()[-600:]}")
    return done.stdout


def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_for(check, what, seconds=30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(0.05)
    raise RuntimeError(f"timed out waiting for {what}")


SETTINGS = """\
[mariadbd]
datadir={dir}/data
socket={dir}/db.sock
pid-file={dir}/db.pid
port={port}
bind-address=127.0.0.1
server_id={server_id}
skip_name_resolve=1
log_bin={dir}/data/mysql-bin
binlog_format=ROW
log_slave_updates=1
# A commit is answered only after the other server has it, or after one second without it.
rpl_semi_sync_master_enabled=ON
rpl_semi_sync_slave_enabled=ON
rpl_semi_sync_master_wait_point=AFTER_SYNC
rpl_semi_sync_master_timeout=1000
plugin_load_add=server_audit
server_audit_logging=ON
server_audit_events=QUERY_DDL
server_audit_file_path={dir}/audit.log
performance_schema=OFF
innodb_buffer_pool_size=6M
innodb_log_file_size=8M
innodb_log_buffer_size=1M
innodb_flush_log_at_trx_commit=2
innodb_use_native_aio=0
innodb_read_io_threads=1
innodb_write_io_threads=1
innodb_purge_threads=1
key_buffer_size=16K
aria_pagecache_buffer_size=128K
max_connections=12
table_open_cache=64
table_definition_cache=400
host_cache_size=0
thread_stack=256K
sort_buffer_size=256K
join_buffer_size=128K
myisam_sort_buffer_size=1M
aria_sort_buffer_size=1M
"""

SEED_SQL = """\
CREATE DATABASE shop;
CREATE TABLE shop.payments (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  idem_key CHAR(36) NOT NULL UNIQUE,
  token VARCHAR(40) NOT NULL,
  amount_cents INT NOT NULL,
  created TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3));
CREATE USER 'shop'@'127.0.0.1';
GRANT SELECT, INSERT ON shop.* TO 'shop'@'127.0.0.1';
CREATE USER 'repl'@'127.0.0.1';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'127.0.0.1';
FLUSH PRIVILEGES;
RESET MASTER;
"""


class Cluster:
    def __init__(self, state):
        self.state = Path(state)
        self.procs = {}
        self.user = os.environ.get("USER") or ("root" if os.geteuid() == 0 else "app")

    # paths
    def dir(self, name):
        return self.state / name

    def sock(self, name):
        return self.dir(name) / "db.sock"

    @property
    def endpoint(self):
        return self.state / "endpoint"

    @property
    def backup(self):
        return self.state / "backup"

    def target(self):
        """Name of the database server the application is pointed at."""
        port = int(self.endpoint.read_text().split("=")[1])
        return next(n for n, p in DB_PORTS.items() if p == port)

    # database
    def sql(self, name, statement, database=None):
        conn = pymysql.connect(unix_socket=str(self.sock(name)), user="root", database=database,
                               autocommit=True, connect_timeout=2, read_timeout=20,
                               cursorclass=pymysql.cursors.DictCursor)
        try:
            with conn.cursor() as cur:
                cur.execute(statement)
                return list(cur.fetchall())
        finally:
            conn.close()

    def keys(self):
        """Every payment key in the database the application uses. Empty when the table is gone."""
        try:
            return [r["idem_key"] for r in self.sql(self.target(), "SELECT idem_key FROM shop.payments")]
        except pymysql.Error:
            return []

    def alive(self, name):
        try:
            self.sql(name, "SELECT 1")
            return True
        except pymysql.Error:
            return False

    def make_seed(self):
        """An initialised data folder that every server starts as a copy of."""
        seed = Path(os.environ.get("DRILL_SEED") or self.state / "seed")
        if (seed / "data" / "mysql").is_dir():
            return seed
        (seed / "data").mkdir(parents=True, exist_ok=True)
        (seed / "my.cnf").write_text(SETTINGS.format(dir=seed, port=3319, server_id=9))
        install = find_binary("mariadb-install-db")
        run(install, f"--defaults-file={seed}/my.cnf", f"--user={self.user}",
            "--auth-root-authentication-method=normal", "--skip-test-db")
        self._spawn("seed", [find_binary("mariadbd"), f"--defaults-file={seed}/my.cnf", f"--user={self.user}"],
                    seed / "err.log")
        conn = None
        try:
            def up():
                nonlocal conn
                try:
                    conn = pymysql.connect(unix_socket=str(seed / "db.sock"), user="root", autocommit=True)
                    return True
                except pymysql.Error:
                    return False
            wait_for(up, "the seed database")
            with conn.cursor() as cur:
                for statement in SEED_SQL.split(";"):
                    if statement.strip():
                        cur.execute(statement)
            conn.close()
        finally:
            self.kill("seed", signal.SIGTERM)
        return seed

    def prepare_db(self, name):
        d = self.dir(name)
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(self.make_seed() / "data", d / "data", ignore=shutil.ignore_patterns("mysql-bin.*"))
        server_id = list(DB_PORTS).index(name) + 1
        (d / "my.cnf").write_text(SETTINGS.format(dir=d, port=DB_PORTS[name], server_id=server_id)
                                  + f"user={self.user}\n")

    def start_db(self, name):
        # The same script the playbooks use, so a server is started one way only.
        run("sh", str(Path(__file__).parent / "playbooks" / "db-start.sh"), str(self.dir(name)),
            find_binary("mariadbd"))
        wait_for(lambda: self.alive(name), f"database {name}")

    def pid(self, name):
        try:
            return int((self.dir(name) / "db.pid").read_text())
        except (OSError, ValueError):
            return None

    def kill_db(self, name, sig=signal.SIGKILL):
        pid = self.pid(name)
        if pid:
            _signal(pid, sig)
            wait_for(lambda: not _running(pid), f"database {name} to stop", 20)

    # the other processes
    def _spawn(self, name, args, log, **env):
        with open(log, "ab") as out:
            self.procs[name] = subprocess.Popen(args, stdout=out, stderr=out, stdin=subprocess.DEVNULL,
                                                start_new_session=True, env={**os.environ, **env})

    def kill(self, name, sig=signal.SIGKILL):
        proc = self.procs.pop(name, None)
        if proc:
            # The whole group: a killed Nginx master would leave its worker holding the port.
            if proc.poll() is None:
                os.killpg(proc.pid, sig)
            proc.wait(timeout=20)

    def running(self, name):
        proc = self.procs.get(name)
        return bool(proc) and proc.poll() is None

    def start_app(self, name):
        if not port_open(APP_PORTS[name]):
            run("sh", str(Path(__file__).parent / "playbooks" / "app-start.sh"), str(self.state), name,
                str(APP_PORTS[name]), sys.executable, str(Path(__file__).parent))
        wait_for(lambda: port_open(APP_PORTS[name]), name)

    def app_pid(self, name):
        try:
            return int((self.state / f"{name}.pid").read_text())
        except (OSError, ValueError):
            return None

    def kill_app(self, name):
        pid = self.app_pid(name)
        if pid:
            _signal(pid, signal.SIGKILL)
            wait_for(lambda: not port_open(APP_PORTS[name]), f"{name} to stop", 10)

    def start_archive(self):
        """Copies the primary's binary log to the backup folder as it is written."""
        target = self.target()
        (self.backup / "binlog").mkdir(parents=True, exist_ok=True)
        first = self.sql(target, "SHOW BINARY LOGS")[0]["Log_name"]
        self._spawn("archive", [find_binary("mariadb-binlog"), "--read-from-remote-server", "--raw",
                                "--stop-never", "--stop-never-slave-server-id=90", "--protocol=TCP",
                                "--host=127.0.0.1", f"--port={DB_PORTS[target]}", "--user=repl",
                                f"--result-file={self.backup}/binlog/", first], self.state / "archive.log")

    # certificates
    def make_certificates(self):
        tls = self.state / "tls"
        tls.mkdir(parents=True, exist_ok=True)
        run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "30", "-subj",
            "/CN=Made-up shop test CA", "-addext", "keyUsage=critical,keyCertSign",
            "-keyout", str(tls / "ca.key"), "-out", str(tls / "ca.crt"))
        run("openssl", "req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=payments.internal",
            "-keyout", str(tls / "server.key"), "-out", str(tls / "server.csr"))
        (tls / "ext.cnf").write_text("subjectAltName=DNS:payments.internal,IP:127.0.0.1\n")
        self.sign(tls / "server.crt")
        (tls / "index.txt").write_text("")
        (tls / "serial").write_text("1000\n")
        (tls / "ca.cnf").write_text(
            f"[ca]\ndefault_ca=d\n[d]\ndatabase={tls}/index.txt\nserial={tls}/serial\nnew_certs_dir={tls}\n"
            "default_md=sha256\npolicy=p\nunique_subject=no\n[p]\ncommonName=supplied\n")
        run("openssl", "ca", "-batch", "-notext", "-config", str(tls / "ca.cnf"), "-cert", str(tls / "ca.crt"),
            "-keyfile", str(tls / "ca.key"), "-in", str(tls / "server.csr"), "-out", str(tls / "expired.crt"),
            "-startdate", "20200101000000Z", "-enddate", "20200102000000Z", "-extfile", str(tls / "ext.cnf"))

    def sign(self, out):
        tls = self.state / "tls"
        run("openssl", "x509", "-req", "-days", "30", "-CA", str(tls / "ca.crt"), "-CAkey", str(tls / "ca.key"),
            "-CAcreateserial", "-in", str(tls / "server.csr"), "-extfile", str(tls / "ext.cnf"), "-out", str(out))

    def start_nginx(self):
        conf = self.state / "nginx.conf"
        template = (Path(__file__).parent / "playbooks" / "nginx.conf").read_text()
        conf.write_text(template.replace("STATE", str(self.state)))
        self._spawn("nginx", [find_binary("nginx"), "-p", str(self.state), "-c", str(conf), "-e",
                              str(self.state / "nginx-error.log")], self.state / "nginx.out")
        wait_for(lambda: port_open(TLS_PORT), "nginx")

    def reload_nginx(self):
        self.procs["nginx"].send_signal(signal.SIGHUP)

    # the whole service
    def up(self):
        """A clean service: db-a takes the writes, db-b replicates it."""
        self.down()
        for folder in ("backup", "db-a", "db-b", "db-c"):
            shutil.rmtree(self.state / folder, ignore_errors=True)
        self.state.mkdir(parents=True, exist_ok=True)
        if not (self.state / "tls" / "expired.crt").exists():
            self.make_certificates()
        shutil.copy(self.state / "tls" / "server.crt", self.state / "tls" / "live.crt")
        for name in ("db-a", "db-b"):
            self.prepare_db(name)
        with open(self.dir("db-b") / "my.cnf", "a") as f:
            f.write("read_only=ON\n")
        self.start_db("db-a")
        self.start_db("db-b")
        self.sql("db-b", f"CHANGE MASTER TO MASTER_HOST='127.0.0.1', MASTER_PORT={DB_PORTS['db-a']}, "
                         "MASTER_USER='repl', MASTER_USE_GTID=slave_pos, MASTER_CONNECT_RETRY=1")
        self.sql("db-b", "START SLAVE")
        self.endpoint.write_text(f"port={DB_PORTS['db-a']}\n")
        wait_for(lambda: self.semi_sync("db-a"), "the replica to connect")
        self.start_archive()
        for name in APP_PORTS:
            self.start_app(name)
        self.start_nginx()

    def semi_sync(self, name):
        rows = self.sql(name, "SHOW GLOBAL STATUS WHERE Variable_name IN "
                              "('Rpl_semi_sync_master_status','Rpl_semi_sync_master_clients')")
        return sorted(r["Value"] for r in rows) == ["1", "ON"]

    def down(self):
        for name in list(self.procs):
            self.kill(name)
        for name in APP_PORTS:
            self.kill_app(name)
        for name in DB_PORTS:
            self.kill_db(name)


def _signal(pid, sig):
    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        pass


def _running(pid):
    # A stopped child that is not yet collected still has a pid; it is not running.
    try:
        os.waitpid(pid, os.WNOHANG)
    except ChildProcessError:
        pass
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False
