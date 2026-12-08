"""Two separate in-memory SQLite databases.

PRIVATE holds transcripts, proposals and the user -> pseudonym map. TELEMETRY holds only
pseudonymous skill events. Everything leaders can reach is a function of TELEMETRY alone.
"""

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time

from coachtel import seed
from coachtel.skills import SKILLS, rule_extract


class Forbidden(Exception):
    pass


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def _connect() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


class Platform:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.private, self.telemetry = _connect(), _connect()
            self.key = secrets.token_bytes(16)
            self.clock = 0
            self.private.executescript(
                """
                CREATE TABLE users(uid TEXT PRIMARY KEY, name TEXT, team TEXT, pid TEXT);
                CREATE TABLE sessions(id TEXT PRIMARY KEY, uid TEXT, week INT, title TEXT,
                                      turns TEXT, guided INT);
                CREATE TABLE proposals(id INTEGER PRIMARY KEY, session_id TEXT, skill TEXT,
                                       level INT, quote TEXT, source TEXT, status TEXT,
                                       history TEXT);
                CREATE TABLE audit(id INTEGER PRIMARY KEY, ts REAL, actor TEXT, action TEXT,
                                   target TEXT, detail TEXT);
                """
            )
            self.telemetry.executescript(
                """
                CREATE TABLE events(proposal_id INTEGER PRIMARY KEY, pid TEXT, team TEXT,
                                    week INT, skill TEXT, level INT);
                CREATE TABLE consent(pid TEXT PRIMARY KEY, shared INT);
                """
            )
            self._load_seed()

    def _pid(self, uid: str) -> str:
        return hmac.new(self.key, uid.encode(), hashlib.sha256).hexdigest()[:10]

    def _load_seed(self):
        for p in seed.people():
            pid = self._pid(p["uid"])
            self.private.execute(
                "INSERT INTO users VALUES(?,?,?,?)", (p["uid"], p["name"], p["team"], pid)
            )
            self.telemetry.execute("INSERT INTO consent VALUES(?,1)", (pid,))
        for s in seed.generate():
            self.private.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?,0)",
                (s.id, s.uid, s.week, s.title, json.dumps(s.turns)),
            )
            for sig in rule_extract([t["text"] for t in s.turns if t["role"] == "user"]):
                pid = self._insert_proposal(s.id, sig.skill, sig.level, sig.quote, "rules")
                self._set_status(pid, "accepted")
        for g in seed.GUIDED:
            turns = []
            for t in g["turns"]:
                turns += [{"role": "user", "text": t}, {"role": "assistant", "text": "Understood."}]
            self.private.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?,1)",
                (g["id"], "u01", seed.WEEKS + 1, g["title"], json.dumps(turns)),
            )
        self.private.commit()
        self.telemetry.commit()

    def user(self, uid: str) -> sqlite3.Row:
        row = self.private.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()
        if not row:
            raise NotFound("no such user")
        return row

    def names(self) -> list[str]:
        return [r["name"] for r in self.private.execute("SELECT name FROM users")]

    def log(self, actor: str, action: str, target: str, detail: dict | None = None):
        self.clock += 1
        self.private.execute(
            "INSERT INTO audit(ts, actor, action, target, detail) VALUES(?,?,?,?,?)",
            (time.time(), actor, action, target, json.dumps(detail or {})),
        )
        self.private.commit()

    def _session_row(self, sid: str, uid: str | None, role: str):
        row = self.private.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
        if not row:
            raise NotFound("no such session")
        if role != "user" or row["uid"] != uid:
            self.log(f"{role}:{uid or '-'}", "denied", sid, {"why": "transcripts are private"})
            raise Forbidden("transcripts are private to their author")
        return row

    def sessions_of(self, uid: str) -> list[dict]:
        rows = self.private.execute(
            "SELECT * FROM sessions WHERE uid=? ORDER BY week, id", (uid,)
        ).fetchall()
        out = []
        for r in rows:
            counts = {
                x["status"]: x["n"]
                for x in self.private.execute(
                    "SELECT status, COUNT(*) n FROM proposals WHERE session_id=? GROUP BY status",
                    (r["id"],),
                )
            }
            out.append(
                {"id": r["id"], "week": r["week"], "title": r["title"],
                 "guided": bool(r["guided"]), "signals": counts}
            )
        return out

    def get_session(self, sid: str, uid: str | None, role: str) -> dict:
        with self.lock:
            r = self._session_row(sid, uid, role)
            self.log(f"user:{uid}", "read_transcript", sid)
            return {
                "id": sid, "week": r["week"], "title": r["title"], "turns": json.loads(r["turns"]),
                "proposals": self.proposals(sid),
            }

    def proposals(self, sid: str) -> list[dict]:
        return [
            {"id": r["id"], "skill": r["skill"], "level": r["level"], "quote": r["quote"],
             "source": r["source"], "status": r["status"],
             "can_undo": len(json.loads(r["history"])) > 1}
            for r in self.private.execute(
                "SELECT * FROM proposals WHERE session_id=? ORDER BY id", (sid,)
            )
        ]

    def user_turns(self, sid: str) -> list[str]:
        row = self.private.execute("SELECT turns FROM sessions WHERE id=?", (sid,)).fetchone()
        return [t["text"] for t in json.loads(row["turns"]) if t["role"] == "user"]

    def _insert_proposal(self, sid, skill, level, quote, source) -> int:
        cur = self.private.execute(
            "INSERT INTO proposals(session_id, skill, level, quote, source, status, history)"
            " VALUES(?,?,?,?,?,?,?)",
            (sid, skill, level, quote, source, "proposed", json.dumps([["proposed", level]])),
        )
        return cur.lastrowid

    def _prop(self, pid: int, uid: str, role: str):
        r = self.private.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone()
        if not r:
            raise NotFound("no such signal")
        self._session_row(r["session_id"], uid, role)
        return r

    def _set_status(self, pid: int, status: str, level: int | None = None, push=True):
        r = self.private.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone()
        level = r["level"] if level is None else level
        hist = json.loads(r["history"])
        if push:
            hist.append([status, level])
        self.private.execute(
            "UPDATE proposals SET status=?, level=?, history=? WHERE id=?",
            (status, level, json.dumps(hist), pid),
        )
        self._sync_event(pid)
        self.private.commit()

    def _sync_event(self, pid: int):
        r = self.private.execute("SELECT * FROM proposals WHERE id=?", (pid,)).fetchone()
        s = self.private.execute("SELECT * FROM sessions WHERE id=?", (r["session_id"],)).fetchone()
        u = self.private.execute("SELECT * FROM users WHERE uid=?", (s["uid"],)).fetchone()
        self.telemetry.execute("DELETE FROM events WHERE proposal_id=?", (pid,))
        if r["status"] == "accepted":
            self.telemetry.execute(
                "INSERT INTO events VALUES(?,?,?,?,?,?)",
                (pid, u["pid"], u["team"], s["week"], r["skill"], r["level"]),
            )
        self.telemetry.commit()

    def set_proposals(self, sid: str, uid: str, signals, source: str, rejected: list[dict]):
        with self.lock:
            self._session_row(sid, uid, "user")
            if self.private.execute(
                "SELECT 1 FROM proposals WHERE session_id=? AND status='accepted'", (sid,)
            ).fetchone():
                raise Conflict("undo the accepted signals before extracting again")
            self.private.execute("DELETE FROM proposals WHERE session_id=?", (sid,))
            for s in signals:
                self._insert_proposal(
                    sid, s.skill, s.level, s.quote, source if s.corroborated else f"{source}, uncorroborated"
                )
            self.private.commit()
            self.log(f"user:{uid}", "extract", sid,
                     {"source": source, "kept": len(signals), "rejected_by_validator": len(rejected)})

    def act(self, pid: int, uid: str, action: str, level: int | None = None) -> dict:
        with self.lock:
            r = self._prop(pid, uid, "user")
            hist = json.loads(r["history"])
            if action == "undo":
                if len(hist) < 2:
                    raise Conflict("nothing to undo")
                hist.pop()
                status, lvl = hist[-1]
                self.private.execute(
                    "UPDATE proposals SET status=?, level=?, history=? WHERE id=?",
                    (status, lvl, json.dumps(hist), pid),
                )
                self._sync_event(pid)
                self.private.commit()
            elif action == "edit":
                if level is None or not 1 <= level <= 3:
                    raise Conflict("level must be 1-3")
                self._set_status(pid, r["status"], level)
                self.private.execute("UPDATE proposals SET source='edited' WHERE id=?", (pid,))
                self.private.commit()
            else:
                self._set_status(pid, {"accept": "accepted", "reject": "rejected"}[action])
            now = self.private.execute("SELECT level FROM proposals WHERE id=?", (pid,)).fetchone()
            self.log(f"user:{uid}", action, f"signal:{pid}", {"skill": r["skill"], "level": now["level"]})
            return self.proposals(r["session_id"])

    def set_consent(self, uid: str, shared: bool):
        with self.lock:
            u = self.user(uid)
            self.telemetry.execute(
                "INSERT OR REPLACE INTO consent VALUES(?,?)", (u["pid"], int(shared))
            )
            self.telemetry.commit()
            self.log(f"user:{uid}", "consent", "rollup", {"shared": shared})

    def consent(self, uid: str) -> bool:
        pid = self.user(uid)["pid"]
        r = self.telemetry.execute("SELECT shared FROM consent WHERE pid=?", (pid,)).fetchone()
        return bool(r["shared"])

    def audit_for(self, actor: str) -> list[dict]:
        rows = self.private.execute(
            "SELECT * FROM audit WHERE actor=? ORDER BY id DESC LIMIT 40", (actor,)
        ).fetchall()
        return [{"id": r["id"], "action": r["action"], "target": r["target"],
                 "detail": json.loads(r["detail"])} for r in rows]

    def audit_counts(self) -> dict:
        return {r["action"]: r["n"] for r in self.private.execute(
            "SELECT action, COUNT(*) n FROM audit GROUP BY action")}

    def skill_names(self):
        return list(SKILLS)
