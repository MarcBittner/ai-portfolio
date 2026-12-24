"""Two SQLite files, because the run journal and the systems it calls never share a transaction."""
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from .rules import Tool

TOOLS = {t.name: t for t in (
    Tool("billing.credit", dedupes_by_key=True, key_hours=24),
    Tool("gift_card.load"),
    Tool("message.send", lookup=True, settle_minutes=5),
)}

JOURNAL = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS member(tenant TEXT, id TEXT, plan TEXT, dues_cents INT, pays TEXT, status TEXT,
  desk_credit TEXT DEFAULT '', PRIMARY KEY(tenant, id));
CREATE TABLE IF NOT EXISTS policy(tenant TEXT, version INT, text TEXT, reading TEXT, PRIMARY KEY(tenant, version));
CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY, tenant TEXT, amenity TEXT, first_day TEXT, last_day TEXT,
  left_out TEXT, created_at TEXT, lease TEXT, lease_until REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS action(id INTEGER PRIMARY KEY, run INT, member TEXT, kind TEXT, parent INT, facts TEXT,
  approval TEXT, approval_no INT DEFAULT 0, sent_call TEXT, key TEXT, attempt_at TEXT, lookup TEXT, receipt TEXT,
  closed TEXT);
CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY, run INT, at TEXT, actor TEXT, text TEXT);
"""
DOWNSTREAM = """
CREATE TABLE IF NOT EXISTS call(id INTEGER PRIMARY KEY, run INT, tool TEXT, tenant TEXT, member TEXT,
  amount_cents INT, key TEXT, at TEXT);
"""


def stamp(t: datetime) -> str:
    return t.isoformat(timespec="minutes")


class Store:
    def __init__(self, path: Path | None):
        if path:
            path.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.j = self._open("journal.db", JOURNAL)
        self.d = self._open("downstream.db", DOWNSTREAM)

    def _open(self, name: str, schema: str) -> sqlite3.Connection:
        c = sqlite3.connect(self.path / name if self.path else ":memory:", isolation_level=None, timeout=10,
                            check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.executescript(schema)
        return c

    def close(self) -> None:
        self.j.close()
        self.d.close()

    def copy(self) -> "Store":
        other = Store(None)
        self.j.backup(other.j)
        self.d.backup(other.d)
        return other

    @contextmanager
    def tx(self):
        self.j.execute("BEGIN IMMEDIATE")
        try:
            yield self.j
        except BaseException:
            self.j.execute("ROLLBACK")
            raise
        self.j.execute("COMMIT")

    def meta(self, k: str) -> str | None:
        r = self.j.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else None

    def set_meta(self, k: str, v: str) -> None:
        self.j.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))

    @property
    def now(self) -> str:
        return self.meta("clock")

    def advance(self, minutes: int) -> None:
        with self.tx():
            self.set_meta("clock", stamp(datetime.fromisoformat(self.now) + timedelta(minutes=minutes)))

    def log(self, run: int, actor: str, text: str) -> None:
        self.j.execute("INSERT INTO event(run,at,actor,text) VALUES(?,?,?,?)", (run, self.now, actor, text))

    # Every read or write of business data names the tenant. There is no method without it.
    def members(self, tenant: str) -> list[dict]:
        return [dict(r) for r in self.j.execute("SELECT * FROM member WHERE tenant=? ORDER BY id", (tenant,))]

    def member(self, tenant: str, member: str) -> dict | None:
        r = self.j.execute("SELECT * FROM member WHERE tenant=? AND id=?", (tenant, member)).fetchone()
        return dict(r) if r else None

    def save_member(self, tenant: str, member: str, **fields) -> None:
        from .engine import Conflict

        names = [k for k in ("dues_cents", "pays", "status", "desk_credit") if k in fields]
        n = self.j.execute(f"UPDATE member SET {','.join(k + '=?' for k in names)} WHERE tenant=? AND id=?",
                           (*(fields[k] for k in names), tenant, member)).rowcount
        if not n:
            raise Conflict(f"{member} is not a member of this business")

    def policy(self, tenant: str) -> dict:
        r = self.j.execute("SELECT * FROM policy WHERE tenant=? ORDER BY version DESC LIMIT 1", (tenant,)).fetchone()
        return {"version": r["version"], "text": r["text"], **json.loads(r["reading"])}

    def save_policy(self, tenant: str, text: str, reading: dict) -> None:
        self.j.execute("INSERT INTO policy SELECT ?, COALESCE(MAX(version),0)+1, ?, ? FROM policy WHERE tenant=?",
                       (tenant, text, json.dumps(reading), tenant))

    # The systems the agent calls. They commit on their own, before the journal hears about it.
    def call(self, call: dict, run: int, key: str) -> str:
        tool = TOOLS[call["tool"]]
        self.d.execute("BEGIN IMMEDIATE")
        try:
            if tool.dedupes_by_key:
                oldest = stamp(datetime.fromisoformat(self.now) - timedelta(hours=tool.key_hours))
                r = self.d.execute("SELECT * FROM call WHERE tool=? AND key=? AND at>?",
                                   (tool.name, key, oldest)).fetchone()
                if r:
                    if (r["tenant"], r["member"], r["amount_cents"]) != (
                            call["tenant"], call["member"], call["amount_cents"]):
                        raise ValueError("This key was used for a different call")
                    return self._receipt(r["id"], tool)
            new = self.d.execute("INSERT INTO call(run,tool,tenant,member,amount_cents,key,at) VALUES(?,?,?,?,?,?,?)",
                                 (run, tool.name, call["tenant"], call["member"], call["amount_cents"], key,
                                  self.now)).lastrowid
            return self._receipt(new, tool)
        finally:
            self.d.execute("COMMIT")

    @staticmethod
    def _receipt(n: int, tool: Tool) -> str:
        return f"{tool.name.split('.')[0]}-{n:04d}"

    def find(self, tool: str, key: str) -> str | None:
        if not TOOLS[tool].lookup:
            raise ValueError(f"{tool} cannot be asked")
        r = self.d.execute("SELECT id FROM call WHERE tool=? AND key=?", (tool, key)).fetchone()
        return self._receipt(r["id"], TOOLS[tool]) if r else None

    def landed(self) -> list[dict]:
        """What the called systems really hold. The worker never reads this; the tests and the audit do."""
        return [dict(r) | {"kind": "message" if r["tool"] == "message.send" else "credit"}
                for r in self.d.execute("SELECT * FROM call ORDER BY id")]

    def evidence(self, tenant: str, tool: str, member: str) -> dict:
        """What a person can open when the software cannot tell: the report that system really has."""
        if tool == "gift_card.load":
            rows = self.d.execute("SELECT at, amount_cents FROM call WHERE tenant=? AND tool=? ORDER BY id",
                                  (tenant, tool))
            return {"title": "Till report: gift card loads",
                    "note": "The till prints time and amount. It does not print the card or the member.",
                    "rows": [dict(r) for r in rows]}
        rows = self.d.execute("SELECT at, amount_cents FROM call WHERE tenant=? AND tool=? AND member=? ORDER BY id",
                              (tenant, tool, member))
        return {"title": f"Billing statement: credits for {member}",
                "note": "The statement prints time and amount. It does not print the key of the call.",
                "rows": [dict(r) for r in rows]}


def wall() -> float:
    return time.time()
