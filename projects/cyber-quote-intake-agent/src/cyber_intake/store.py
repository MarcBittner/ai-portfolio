"""The system of record: SQLite, one database per visitor, with versioned quotes."""

import hashlib
import json
import secrets
import sqlite3
import threading

from cyber_intake.cases import ACCOUNTS

SCHEMA = """
CREATE TABLE accounts (domain TEXT PRIMARY KEY, company TEXT NOT NULL,
  mfa_remote INT, open_rdp INT, offline_backups INT, edr INT, prior_claims INT, scan_up INT);
CREATE TABLE quotes (domain TEXT PRIMARY KEY REFERENCES accounts(domain),
  status TEXT NOT NULL, premium_usd INT NOT NULL, limit_usd INT NOT NULL, version INT NOT NULL);
CREATE TABLE changes (id TEXT PRIMARY KEY, domain TEXT NOT NULL, state TEXT NOT NULL,
  before_json TEXT, after_json TEXT NOT NULL);
CREATE TABLE audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT, action TEXT,
  detail TEXT, prev TEXT, hash TEXT);
"""


class Refused(Exception):
    pass


class Store:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.tokens: dict[str, tuple[str, str]] = {}
        self.db.executescript(SCHEMA)
        self.db.executemany(
            "INSERT INTO accounts (company, domain, mfa_remote, open_rdp, offline_backups,"
            " edr, prior_claims, scan_up) VALUES (?,?,?,?,?,?,?,?)", ACCOUNTS)

    def one(self, sql: str, *args) -> dict | None:
        with self.lock:
            row = self.db.execute(sql, args).fetchone()
        return dict(row) if row else None

    def rows(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def log(self, actor: str, action: str, detail: str) -> None:
        with self.lock:
            last = self.one("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1")
            prev = last["hash"] if last else "start"
            digest = _digest(prev, actor, action, detail)
            self.db.execute(
                "INSERT INTO audit (actor, action, detail, prev, hash) VALUES (?,?,?,?,?)",
                (actor, action, detail, prev, digest))

    def audit_intact(self) -> bool:
        prev = "start"
        for r in self.rows("SELECT * FROM audit ORDER BY seq"):
            if r["prev"] != prev or r["hash"] != _digest(prev, r["actor"], r["action"],
                                                         r["detail"]):
                return False
            prev = r["hash"]
        return True

    def tamper(self) -> None:
        with self.lock:
            self.db.execute(
                "UPDATE audit SET detail = detail || ' (edited)' WHERE seq ="
                " (SELECT MIN(seq) FROM audit)")

    def stage(self, domain: str, premium: int, limit: int) -> str:
        with self.lock:
            before = self.one("SELECT * FROM quotes WHERE domain = ?", domain)
            change = "chg-" + secrets.token_hex(3)
            after = {"domain": domain, "status": "quoted", "premium_usd": premium,
                     "limit_usd": limit, "version": (before["version"] + 1 if before else 1)}
            self.db.execute(
                "UPDATE changes SET state = 'superseded' WHERE domain = ? AND state = 'staged'",
                (domain,))
            self.db.execute(
                "INSERT INTO changes VALUES (?,?,'staged',?,?)",
                (change, domain, json.dumps(before) if before else None, json.dumps(after)))
            self.log("agent", "stage_quote", f"{change} {domain} ${premium:,}")
        return change

    def mint(self, change: str, purpose: str) -> str:
        """Only the human-facing API calls this; no MCP tool can."""
        token = secrets.token_urlsafe(16)
        with self.lock:
            self.tokens[token] = (change, purpose)
        return token

    def _spend(self, token: str, change: str, purpose: str, tool: str) -> None:
        if self.tokens.get(token) != (change, purpose):
            self.log("agent", "refused", f"{tool} {change}: no human approval")
            raise Refused(f"{tool} needs a single-use approval from a person")
        del self.tokens[token]

    def commit(self, change: str, token: str) -> dict:
        with self.lock:
            self._spend(token, change, "commit", "commit_quote")
            c = self.one("SELECT * FROM changes WHERE id = ?", change)
            if not c or c["state"] != "staged":
                raise Refused("that change is not waiting for approval")
            q = json.loads(c["after_json"])
            self._write(q)
            self.db.execute("UPDATE changes SET state = 'committed' WHERE id = ?", (change,))
            self.log("underwriter", "commit_quote", f"{change} version {q['version']}")
        return q

    def rollback(self, change: str, token: str) -> dict | None:
        with self.lock:
            self._spend(token, change, "rollback", "rollback_quote")
            c = self.one("SELECT * FROM changes WHERE id = ?", change)
            if not c or c["state"] != "committed":
                raise Refused("only a committed change can be rolled back")
            current = self.one("SELECT * FROM quotes WHERE domain = ?", c["domain"])
            if current != json.loads(c["after_json"]):
                raise Refused("a later change touched this record; roll that back first")
            before = json.loads(c["before_json"]) if c["before_json"] else None
            if before:
                self._write(before)
            else:
                self.db.execute("DELETE FROM quotes WHERE domain = ?", (c["domain"],))
            self.db.execute("UPDATE changes SET state = 'rolled_back' WHERE id = ?", (change,))
            self.log("underwriter", "rollback_quote", change)
        return before

    def _write(self, q: dict) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO quotes VALUES"
            " (:domain, :status, :premium_usd, :limit_usd, :version)", q)


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:16]
