"""In-memory SQLite workspace with a tenant policy layer.

Every read and write goes through `Repo`, which is built for one `Principal` and
appends the same predicates the Postgres policies in supabase/migrations use. There
is no unscoped query path from the API. A row the principal cannot see is reported as
not found, so ids do not reveal what exists in another tenant."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass

from board_gov import auth, data

WRITE_ROLES = ("chair", "secretary")
MEMBER_ROLES = ("chair", "secretary", "member")

SCHEMA = """
CREATE TABLE orgs(id TEXT PRIMARY KEY, name TEXT, kind TEXT);
CREATE TABLE users(id TEXT PRIMARY KEY, org_id TEXT, name TEXT, email TEXT UNIQUE, role TEXT,
                   salt BLOB, pw_hash TEXT);
CREATE TABLE grants(funder_org TEXT, grantee_org TEXT);
CREATE TABLE meetings(id TEXT PRIMARY KEY, org_id TEXT, title TEXT, date TEXT, shared INTEGER,
                      summary TEXT, summary_source TEXT, summary_tier TEXT, summary_note TEXT);
CREATE TABLE lines(id TEXT PRIMARY KEY, meeting_id TEXT, org_id TEXT, n INTEGER, speaker TEXT,
                   text TEXT);
CREATE TABLE decisions(id TEXT PRIMARY KEY, meeting_id TEXT, org_id TEXT, line_n INTEGER,
                       text TEXT);
CREATE TABLE items(id TEXT PRIMARY KEY, meeting_id TEXT, org_id TEXT, line_n INTEGER, text TEXT,
                   owner_id TEXT, owner_label TEXT, due TEXT, due_text TEXT, flag TEXT,
                   state TEXT, prev_state TEXT, source TEXT, done INTEGER DEFAULT 0);
CREATE TABLE audit(org_id TEXT, seq INTEGER, ts REAL, actor_id TEXT, actor TEXT, action TEXT,
                   target TEXT, ai INTEGER, detail TEXT, prev_hash TEXT, hash TEXT,
                   PRIMARY KEY(org_id, seq));
"""

_PW_SALT = b"synthetic-salt"
_PW_HASH = auth.hash_password(data.DEMO_PASSWORD, _PW_SALT)


class Denied(Exception):
    def __init__(self, kind: str, why: str):
        super().__init__(why)
        self.kind = kind
        self.why = why


def not_found() -> Denied:
    return Denied("not_found", "not found")


def forbidden(why: str) -> Denied:
    return Denied("forbidden", why)


@dataclass(frozen=True)
class Principal:
    user_id: str
    org_id: str
    role: str
    name: str


def _hash_entry(prev: str, fields: dict) -> str:
    blob = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev + blob).encode()).hexdigest()


class Store:
    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.sessions = auth.Sessions()
        self.created = time.time()
        self.db.executescript(SCHEMA)
        self._seed()

    def _seed(self) -> None:
        org_id = {o["slug"]: data.uid("org", o["slug"]) for o in data.ORGS}
        for o in data.ORGS:
            self.db.execute("INSERT INTO orgs VALUES(?,?,?)", (org_id[o["slug"]], o["name"],
                                                               o["kind"]))
        for u in data.USERS:
            email = data.email(u["name"])
            self.db.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?)",
                            (data.uid("user", email), org_id[u["org"]], u["name"], email,
                             u["role"], _PW_SALT, _PW_HASH))
        for funder, grantee in data.GRANTS:
            self.db.execute("INSERT INTO grants VALUES(?,?)", (org_id[funder], org_id[grantee]))
        for m in data.MEETINGS:
            mid = data.uid("meeting", m["key"])
            self.db.execute(
                "INSERT INTO meetings VALUES(?,?,?,?,?,NULL,NULL,NULL,NULL)",
                (mid, org_id[m["org"]], m["title"], m["date"], int(m["shared"])))
            for n, (speaker, text) in enumerate(m["lines"], 1):
                self.db.execute("INSERT INTO lines VALUES(?,?,?,?,?,?)",
                                (data.uid("line", m["key"], str(n)), mid, org_id[m["org"]], n,
                                 speaker, text))
        self.db.commit()

    def user_by_email(self, email: str):
        with self.lock:
            return self.db.execute("SELECT * FROM users WHERE email=?",
                                   (email.strip().lower(),)).fetchone()

    def principal(self, user_id: str) -> Principal | None:
        with self.lock:
            r = self.db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        return Principal(r["id"], r["org_id"], r["role"], r["name"]) if r else None

    def audit_append(self, org_id: str, actor_id: str, actor: str, action: str, target: str,
                     ai: bool = False, detail: str = "") -> None:
        with self.lock:
            last = self.db.execute("SELECT seq, hash FROM audit WHERE org_id=? ORDER BY seq DESC "
                                   "LIMIT 1", (org_id,)).fetchone()
            seq, prev = (last["seq"] + 1, last["hash"]) if last else (1, "genesis")
            ts = round(time.time(), 3)
            fields = {"org": org_id, "seq": seq, "ts": ts, "actor": actor_id, "name": actor,
                      "action": action, "target": target, "ai": int(ai), "detail": detail}
            self.db.execute("INSERT INTO audit VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (org_id, seq, ts, actor_id, actor, action, target, int(ai), detail,
                             prev, _hash_entry(prev, fields)))
            self.db.commit()

    def verify_chain(self, org_id: str) -> dict:
        with self.lock:
            rows = self.db.execute("SELECT * FROM audit WHERE org_id=? ORDER BY seq",
                                   (org_id,)).fetchall()
        prev = "genesis"
        for r in rows:
            fields = {"org": org_id, "seq": r["seq"], "ts": r["ts"], "actor": r["actor_id"],
                      "name": r["actor"], "action": r["action"], "target": r["target"],
                      "ai": r["ai"], "detail": r["detail"]}
            if r["prev_hash"] != prev or r["hash"] != _hash_entry(prev, fields):
                return {"ok": False, "entries": len(rows), "broken_at": r["seq"]}
            prev = r["hash"]
        return {"ok": True, "entries": len(rows), "broken_at": None}

    def repo(self, principal: Principal) -> Repo:
        return Repo(self, principal)


class Repo:
    """Row policies for one principal. Mirrors supabase/migrations/0001_foundation.sql."""

    def __init__(self, store: Store, p: Principal):
        self.s = store
        self.p = p

    def _q(self, sql: str, args=()):
        with self.s.lock:
            return self.s.db.execute(sql, args).fetchall()

    VISIBLE = ("(m.org_id = :org OR (m.shared = 1 AND m.org_id IN "
               "(SELECT grantee_org FROM grants WHERE funder_org = :org)))")

    def _meeting_row(self, meeting_id: str):
        rows = self._q(f"SELECT m.* FROM meetings m WHERE m.id = :id AND {self.VISIBLE}",
                       {"id": meeting_id, "org": self.p.org_id})
        return rows[0] if rows else None

    def _require_write(self) -> None:
        if self.p.role not in WRITE_ROLES:
            raise forbidden(f"role {self.p.role} cannot change records")

    def _write_target(self, meeting_id: str):
        m = self._meeting_row(meeting_id)
        if m is None:
            raise not_found()
        self._require_write()
        if m["org_id"] != self.p.org_id:
            raise forbidden("read-only access to another organisation")
        return m

    def me(self) -> dict:
        org = self._q("SELECT * FROM orgs WHERE id=?", (self.p.org_id,))[0]
        names = ([m["name"] for m in self.members()] if self.p.role in MEMBER_ROLES else [])
        return {"user_id": self.p.user_id, "name": self.p.name, "role": self.p.role,
                "org": org["name"], "org_kind": org["kind"], "members": names}

    def members(self, org_id: str | None = None) -> list[dict]:
        org_id = org_id or self.p.org_id
        if org_id != self.p.org_id:
            raise not_found()
        return [dict(r) for r in self._q(
            "SELECT id, name, role FROM users WHERE org_id=? AND role IN (?,?,?)",
            (org_id, *MEMBER_ROLES))]

    def list_meetings(self) -> list[dict]:
        rows = self._q(
            "SELECT m.*, o.name AS org_name, "
            "(SELECT COUNT(*) FROM items i WHERE i.meeting_id = m.id) AS n_items, "
            "(SELECT COUNT(*) FROM items i WHERE i.meeting_id = m.id AND i.state='accepted') "
            f"AS n_accepted FROM meetings m JOIN orgs o ON o.id = m.org_id WHERE {self.VISIBLE} "
            "ORDER BY m.date DESC", {"org": self.p.org_id})
        return [dict(r) for r in rows]

    def get_meeting(self, meeting_id: str) -> dict:
        m = self._meeting_row(meeting_id)
        if m is None:
            raise not_found()
        out = dict(m)
        out["lines"] = [dict(r) for r in self._q(
            "SELECT n, speaker, text FROM lines WHERE meeting_id=? ORDER BY n", (meeting_id,))]
        out["decisions"] = [dict(r) for r in self._q(
            "SELECT * FROM decisions WHERE meeting_id=? ORDER BY line_n", (meeting_id,))]
        out["items"] = [dict(r) for r in self._q(
            "SELECT * FROM items WHERE meeting_id=? ORDER BY line_n", (meeting_id,))]
        out["can_write"] = (m["org_id"] == self.p.org_id and self.p.role in WRITE_ROLES)
        return out

    def create_meeting(self, title: str, date: str, lines: list[tuple[str, str]],
                       org_id: str | None = None) -> str:
        self._require_write()
        if org_id is not None and org_id != self.p.org_id:
            raise forbidden("new row violates row-level security policy")
        mid = data.uid("meeting", self.p.org_id, title, date, str(time.time()))
        with self.s.lock:
            self.s.db.execute("INSERT INTO meetings VALUES(?,?,?,?,0,NULL,NULL,NULL,NULL)",
                              (mid, self.p.org_id, title, date))
            for n, (speaker, text) in enumerate(lines, 1):
                self.s.db.execute("INSERT INTO lines VALUES(?,?,?,?,?,?)",
                                  (data.uid("line", mid, str(n)), mid, self.p.org_id, n, speaker,
                                   text))
            self.s.db.commit()
        self.s.audit_append(self.p.org_id, self.p.user_id, self.p.name, "meeting.create", mid)
        return mid

    def save_analysis(self, meeting_id: str, result: dict) -> None:
        m = self._write_target(meeting_id)
        with self.s.lock:
            db = self.s.db
            db.execute("DELETE FROM items WHERE meeting_id=? AND state='proposed'", (meeting_id,))
            db.execute("DELETE FROM decisions WHERE meeting_id=?", (meeting_id,))
            for d in result["decisions"]:
                db.execute("INSERT INTO decisions VALUES(?,?,?,?,?)",
                           (data.uid("dec", meeting_id, str(d["line"])), meeting_id,
                            m["org_id"], d["line"], d["text"]))
            for it in result["items"]:
                db.execute("INSERT OR IGNORE INTO items VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,'ai',0)",
                           (data.uid("item", meeting_id, str(it["line"]), it["text"]),
                            meeting_id, m["org_id"], it["line"], it["text"], it["owner_id"],
                            it["owner_label"], it["due"], it["due_text"], it["flag"],
                            "proposed"))
            db.execute("UPDATE meetings SET summary=?, summary_source=?, summary_tier=?, "
                       "summary_note=? WHERE id=?",
                       (result["summary"], result["summary_source"], result.get("tier"),
                        result.get("note"), meeting_id))
            db.commit()
        self.s.audit_append(self.p.org_id, self.p.user_id, self.p.name, "minutes.generate",
                            meeting_id, ai=True,
                            detail=f"{len(result['items'])} items proposed, "
                                   f"summary by {result['summary_source']}")

    def decide_item(self, item_id: str, decision: str) -> dict:
        rows = self._q("SELECT * FROM items WHERE id=?", (item_id,))
        if not rows or self._meeting_row(rows[0]["meeting_id"]) is None:
            raise not_found()
        it = rows[0]
        self._require_write()
        if it["org_id"] != self.p.org_id:
            raise forbidden("read-only access to another organisation")
        if decision in ("accept", "reject"):
            if it["state"] != "proposed":
                raise Denied("conflict", f"item is already {it['state']}; undo it first")
            if decision == "accept" and it["owner_id"] is None:
                raise Denied("conflict", "an item needs an assignable owner before it can be "
                                         "accepted")
            new, prev = ("accepted" if decision == "accept" else "rejected"), it["state"]
        elif decision == "undo":
            if it["prev_state"] is None:
                raise Denied("conflict", "nothing to undo")
            new, prev = it["prev_state"], None
        else:
            raise Denied("bad_request", "decision must be accept, reject or undo")
        with self.s.lock:
            self.s.db.execute("UPDATE items SET state=?, prev_state=?, done=0 WHERE id=?",
                              (new, prev, item_id))
            self.s.db.commit()
        self.s.audit_append(self.p.org_id, self.p.user_id, self.p.name, f"item.{decision}",
                            item_id, ai=it["source"] == "ai",
                            detail=f"{it['state']} -> {new}: {it['text'][:60]}")
        return {"state": new}

    def mark_done(self, item_id: str) -> dict:
        rows = self._q("SELECT * FROM items WHERE id=?", (item_id,))
        if not rows or self._meeting_row(rows[0]["meeting_id"]) is None:
            raise not_found()
        it = rows[0]
        if self.p.role not in MEMBER_ROLES or it["org_id"] != self.p.org_id:
            raise forbidden("only a member of the owning organisation can update an item")
        if it["owner_id"] != self.p.user_id:
            raise forbidden("members can only mark their own action items done")
        if it["state"] != "accepted":
            raise Denied("conflict", "only accepted items can be marked done")
        with self.s.lock:
            self.s.db.execute("UPDATE items SET done=1-done WHERE id=?", (item_id,))
            self.s.db.commit()
        self.s.audit_append(self.p.org_id, self.p.user_id, self.p.name, "item.done", item_id,
                            detail=it["text"][:60])
        return {"done": 1 - it["done"]}

    def set_shared(self, meeting_id: str, shared: bool) -> None:
        self._write_target(meeting_id)
        if self.p.role != "chair":
            raise forbidden("only the chair can change what is shared with the funder")
        with self.s.lock:
            self.s.db.execute("UPDATE meetings SET shared=? WHERE id=?",
                              (int(shared), meeting_id))
            self.s.db.commit()
        self.s.audit_append(self.p.org_id, self.p.user_id, self.p.name,
                            "meeting.share" if shared else "meeting.unshare", meeting_id)

    def audit_log(self) -> dict:
        if self.p.role != "chair":
            raise forbidden("only the chair can read the audit log")
        rows = self._q("SELECT seq, ts, actor, action, target, ai, detail, hash FROM audit "
                       "WHERE org_id=? ORDER BY seq DESC", (self.p.org_id,))
        return {"entries": [dict(r) for r in rows],
                "chain": self.s.verify_chain(self.p.org_id)}
