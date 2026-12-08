"""One rehearsal: copy, replicate, freeze, verify, switch, roll back, while a writer keeps signing petitions.
Every verdict comes from what the two servers actually hold; the injected fault is never consulted for it."""

from __future__ import annotations

import secrets
import threading
import time

import pymysql

from . import data
from .faults import FAULTS
from .servers import ADMIN, APP, DB, PORTS, REPL, Servers

GTID_WAIT_S = 3
TABLES = ("supporter", "signature", "mailing_open", "legacy_zip")


class Writer(threading.Thread):
    """The application: signs a petition every few milliseconds against whichever server is active."""

    def __init__(self, servers: Servers):
        super().__init__(daemon=True)
        self.servers, self.target = servers, "onprem"
        self.acked: list[str] = []
        self.refused = 0
        self.stalls: list[float] = []
        self._halt = threading.Event()

    def run(self) -> None:
        conns: dict[str, pymysql.Connection] = {}
        failing_since = None
        while not self._halt.wait(0.01):
            ref, name = secrets.token_hex(6), self.target
            try:
                conn = conns.get(name) or self.servers.conn(name, APP)
                conns[name] = conn
                with conn.cursor() as q:
                    q.execute("INSERT INTO signature (supporter_id, petition, client_ref) VALUES (%s,%s,%s)",
                              (1 + len(self.acked) % data.SUPPORTERS, "clean-rivers", ref))
                self.acked.append(ref)
                if failing_since:
                    self.stalls.append(time.monotonic() - failing_since)
                    failing_since = None
            except pymysql.err.MySQLError:
                self.refused += 1
                failing_since = failing_since or time.monotonic()
                conns.pop(name, None)
        for c in conns.values():
            c.close()

    def stop(self) -> None:
        self._halt.set()
        self.join(10)


class Run:
    def __init__(self, servers: Servers, fault: str):
        self.s, self.fault = servers, fault
        self.steps: list[dict] = []
        self.t0 = time.monotonic()

    def step(self, ident: str, title: str, ok: bool, evidence: str, command: str = "") -> bool:
        self.steps.append({"id": ident, "title": title, "ok": ok, "evidence": evidence, "command": command,
                           "at_ms": int((time.monotonic() - self.t0) * 1000)})
        return ok

    def follow(self, replica: str, source: str, position: str, delay: int = 0) -> None:
        self.s.sql(replica, f"SET GLOBAL gtid_slave_pos='{position}'",
                   f"CHANGE MASTER TO MASTER_HOST='127.0.0.1', MASTER_PORT={PORTS[source]}, MASTER_USER='{REPL[0]}',"
                   f" MASTER_PASSWORD='{REPL[1]}', MASTER_USE_GTID=slave_pos, MASTER_DELAY={delay},"
                   " MASTER_SSL_VERIFY_SERVER_CERT=0", "START SLAVE")

    def caught_up(self, replica: str, position: str) -> bool:
        return self.s.one(replica, f"SELECT MASTER_GTID_WAIT('{position}', {GTID_WAIT_S})") == 0

    def position(self, name: str) -> str:
        return self.s.one(name, "SELECT @@gtid_binlog_pos")

    def fingerprint(self, name: str) -> dict[str, tuple[int, int]]:
        return {t: (self.s.one(name, f"SELECT COUNT(*) FROM {DB}.{t}"),
                    self.s.sql(name, f"CHECKSUM TABLE {DB}.{t}")[0][1]) for t in TABLES}

    def missing(self, name: str, refs: list[str]) -> int:
        have = {r[0] for r in self.s.sql(name, f"SELECT client_ref FROM {DB}.signature")}
        return len(set(refs) - have)


def _unfreeze(run: Run, writer: Writer) -> None:
    run.s.sql("onprem", "SET GLOBAL read_only=0")
    time.sleep(0.4)
    lost = run.missing("onprem", list(writer.acked))
    run.step("abort", "Abort: reopen the old server, application never moved", lost == 0,
             f"{lost} acknowledged signatures missing on the old server", "SET GLOBAL read_only=0;")


def _cutover(run: Run, writer: Writer) -> tuple[str, bool]:
    """Returns (cause, cut_over). cause is '' while nothing is wrong."""
    s = run.s
    warnings = []
    for title, query in data.PREFLIGHT:
        found = [r[0] for r in s.sql("onprem", query)]
        if found:
            warnings.append(f"{title}: {', '.join(found)}")
    run.step("preflight", "Preflight the source schema", True,
             "; ".join(warnings) or "no findings", "SELECT ... FROM information_schema")
    writer.start()
    time.sleep(0.3)
    position, size = s.copy()
    run.step("copy", "Take a consistent dump and load it into the new server", True,
             f"{size // 1024} KB loaded, snapshot at GTID {position}",
             "mariadb-dump --single-transaction --master-data=2 --gtid")
    run.follow("cloud", "onprem", position, delay=60 if run.fault == "replica_lag" else 0)
    if run.fault == "data_drift":
        with s.conn("cloud", ADMIN) as c, c.cursor() as q:
            q.execute("UPDATE supporter SET subscribed=0 WHERE id <= 25")
    time.sleep(0.5)
    behind = int(s.one("onprem", "SELECT COUNT(*) FROM supporters.signature")
                 - s.one("cloud", "SELECT COUNT(*) FROM supporters.signature"))
    run.step("replicate", "New server follows the old one while the application keeps writing", True,
             f"replication started; new server {max(behind, 0)} signatures behind", "CHANGE MASTER TO ...; START SLAVE;")

    s.sql("onprem", "SET GLOBAL read_only=1")
    frozen = run.position("onprem")
    run.step("freeze", "Write freeze: old server read-only", True, f"frozen at GTID {frozen}", "SET GLOBAL read_only=1;")
    if run.fault == "straggler_writer":
        with s.conn("onprem", ADMIN) as c, c.cursor() as q:
            q.execute("INSERT INTO signature (supporter_id, petition, client_ref) VALUES (1,'nightly-import',%s)",
                      (secrets.token_hex(6),))
    if not run.step("drain", "New server applies everything up to the freeze point", run.caught_up("cloud", frozen),
                    f"MASTER_GTID_WAIT('{frozen}', {GTID_WAIT_S}s) "
                    + ("reached" if run.caught_up("cloud", frozen) else "timed out"), "SELECT MASTER_GTID_WAIT(...);"):
        return "replica_lag", False
    old, new = run.fingerprint("onprem"), run.fingerprint("cloud")
    differing = [t for t in TABLES if old[t] != new[t]]
    now = run.position("onprem")
    if not run.step("quiet", "Nothing wrote to the old server after the freeze", now == frozen,
                    f"GTID at freeze {frozen}, now {now}", "SELECT @@gtid_binlog_pos;"):
        return "straggler_writer", False
    detail = ", ".join(f"{t}: old {old[t][0]} rows crc {old[t][1]}, new {new[t][0]} rows crc {new[t][1]}"
                       for t in differing) or f"{len(TABLES)} tables match on row count and checksum"
    if not run.step("verify", "Both copies are identical", not differing, detail, "CHECKSUM TABLE ...;"):
        return "data_drift", False

    s.sql("cloud", "STOP SLAVE", "RESET SLAVE ALL")
    if run.fault != "no_rollback_path":
        run.follow("onprem", "cloud", frozen)
        run.step("reverse", "Old server now follows the new one (the way back)", True,
                 f"reverse replication from GTID {frozen}", "CHANGE MASTER TO ... (on the old server); START SLAVE;")
    writer.target = "cloud"
    time.sleep(0.8)
    lost = run.missing("cloud", list(writer.acked))
    run.step("switch", "Point the application at the new server", lost == 0,
             f"{len(writer.acked)} signatures acknowledged so far, {lost} missing on the new server", "repoint DB_HOST")
    return "", True


def _rollback(run: Run, writer: Writer) -> str:
    s = run.s
    s.sql("cloud", "SET GLOBAL read_only=1")
    frozen = run.position("cloud")
    following = bool(s.sql("onprem", "SHOW SLAVE STATUS"))
    reached = following and run.caught_up("onprem", frozen)
    lost = run.missing("onprem", list(writer.acked))
    if not run.step("rollback-check", "Rollback check: does the old server hold every acknowledged write?",
                    reached and lost == 0, f"old server {'is' if following else 'is not'} following the new one; "
                    f"{lost} acknowledged signatures would be lost by going back", "SELECT MASTER_GTID_WAIT(...);"):
        s.sql("cloud", "SET GLOBAL read_only=0")
        return "no_rollback_path"
    s.sql("onprem", "STOP SLAVE", "RESET SLAVE ALL", "SET GLOBAL read_only=0")
    writer.target = "onprem"
    time.sleep(0.5)
    lost = run.missing("onprem", list(writer.acked))
    run.step("rollback", "Rehearse the way back: application returns to the old server", lost == 0,
             f"{lost} acknowledged signatures missing after going back", "repoint DB_HOST")
    return ""


def rehearse(servers: Servers, fault: str) -> dict:
    if fault not in FAULTS:
        raise ValueError(f"unknown fault {fault}")
    run = Run(servers, fault)
    servers.reset()
    with servers.root_conn("onprem") as c, c.cursor() as q:
        for statement in data.seed_statements():
            q.execute(statement)
    writer = Writer(servers)
    try:
        cause, cut = _cutover(run, writer)
        if cause:
            _unfreeze(run, writer)
        elif cut:
            cause = _rollback(run, writer)
    finally:
        if writer.is_alive():
            writer.stop()
    return {
        "fault": fault, "verdict": "NO-GO" if cause else "GO", "cause": cause or "none", "steps": run.steps,
        "writes_acknowledged": len(writer.acked), "writes_refused": writer.refused,
        "longest_write_pause_ms": int(max(writer.stalls, default=0) * 1000),
        "duration_ms": int((time.monotonic() - run.t0) * 1000),
    }
