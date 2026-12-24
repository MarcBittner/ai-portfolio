"""Findings register: database settings are read and fixed for real; OS packages are simulated."""

import hashlib
from datetime import UTC, datetime, timedelta

from psycopg import sql

from . import db

EVIDENCE_DAYS = 30

SETTINGS = [
    ("EX-DB-01", "Passwords are stored with SCRAM-SHA-256", "password_encryption", "scram-sha-256", "md5", -6),
    ("EX-DB-02", "Every connection is logged", "log_connections", "on", "off", 12),
    ("EX-DB-03", "Schema changes are logged", "log_statement", "ddl", "none", 20),
    ("EX-DB-04", "Idle open transactions are ended", "idle_in_transaction_session_timeout", "15min", "0", 45),
]
PACKAGES = [
    ("IAVM-EX-101", "Application server: remote code execution fix", "app server host", -2),
    ("IAVM-EX-102", "TLS library: certificate parsing fix", "database host", 9),
]


def _alter(name, value):
    with db.connect() as c:
        c.execute(sql.SQL("alter system set {} = {}").format(sql.Identifier(name), sql.Literal(value)))
        c.execute("select pg_reload_conf()")


def _show(name):
    with db.connect() as c:
        return c.execute(sql.SQL("show {}").format(sql.Identifier(name))).fetchone()[0]


class Register:
    def __init__(self):
        for _, _, name, _, weak, _ in SETTINGS:
            _alter(name, weak)
        now = datetime.now(UTC)
        self.due = {f[0]: now + timedelta(days=f[-1]) for f in SETTINGS}
        self.due.update({p[0]: now + timedelta(days=p[-1]) for p in PACKAGES})
        self.patched = set()
        self.evidence = {}

    def collect(self, finding_id, now=None):
        now = now or datetime.now(UTC)
        for fid, _, name, want, _, _ in SETTINGS:
            if fid == finding_id:
                got = _show(name)
                return self._record(fid, f"SHOW {name}", got, got == want, now)
        for fid, _, host, _ in PACKAGES:
            if fid == finding_id:
                done = fid in self.patched
                return self._record(fid, f"package check on {host} (simulated)",
                                    "fixed version" if done else "vulnerable version", done, now)
        raise KeyError(finding_id)

    def _record(self, fid, command, output, ok, now):
        text = f"{fid}|{command}|{output}|{now.isoformat()}"
        self.evidence[fid] = {"command": command, "output": output, "ok": ok, "at": now,
                              "sha256": hashlib.sha256(text.encode()).hexdigest()[:16]}
        return self.evidence[fid]

    def remediate(self, finding_id):
        for fid, _, name, want, _, _ in SETTINGS:
            if fid == finding_id:
                _alter(name, want)
                return f"ALTER SYSTEM SET {name} = '{want}'; SELECT pg_reload_conf();"
        if finding_id in {p[0] for p in PACKAGES}:
            self.patched.add(finding_id)
            return f"Apply vendor update for {finding_id} (simulated)"
        raise KeyError(finding_id)

    def rows(self, now=None):
        now = now or datetime.now(UTC)
        items = [(f[0], f[1], "STIG setting") for f in SETTINGS] + [(p[0], p[1], "IAVM notice") for p in PACKAGES]
        out = []
        for fid, title, kind in items:
            ev = self.evidence.get(fid)
            due = self.due[fid]
            if ev and ev["ok"] and now - ev["at"] <= timedelta(days=EVIDENCE_DAYS):
                status = "closed with evidence"
            elif ev and ev["ok"]:
                status = "evidence out of date"
            elif due < now:
                status = "overdue"
            else:
                status = "open"
            out.append({"id": fid, "title": title, "kind": kind, "due": due.date().isoformat(), "status": status,
                        "evidence": None if not ev else {**ev, "at": ev["at"].strftime("%Y-%m-%d %H:%M UTC")}})
        return out
