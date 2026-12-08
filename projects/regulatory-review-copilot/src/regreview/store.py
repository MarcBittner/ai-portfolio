"""Review queue, audit log and expert-added eval cases (in-memory SQLite, capped)."""

import json
import sqlite3
import threading
import time

from regreview.cases import Case

MAX_ROWS = 300


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.executescript("""
        CREATE TABLE queue(id INTEGER PRIMARY KEY, kind TEXT, question TEXT, status TEXT, reason TEXT,
                           proposed TEXT, citation TEXT, created REAL);
        CREATE TABLE audit(id INTEGER PRIMARY KEY, ts REAL, actor TEXT, action TEXT, item INTEGER, detail TEXT);
        CREATE TABLE cases(id TEXT PRIMARY KEY, question TEXT, doc TEXT, expect TEXT, doc_type TEXT, item INTEGER);
        """)

    def _audit(self, actor: str, action: str, item: int | None, detail: dict) -> None:
        self.db.execute(
            "INSERT INTO audit(ts,actor,action,item,detail) VALUES(?,?,?,?,?)",
            (time.time(), actor, action, item, json.dumps(detail)),
        )

    def enqueue(
        self, kind: str, question: str, reason: str, proposed: str | None, citation: dict | None
    ) -> int:
        with self.lock:
            row = self.db.execute(
                "SELECT id FROM queue WHERE question=? AND kind=? AND status='open'", (question, kind)
            ).fetchone()
            if row:
                return row[0]
            if self.db.execute("SELECT COUNT(*) FROM queue").fetchone()[0] >= MAX_ROWS:
                raise OverflowError("review queue is full")
            cur = self.db.execute(
                "INSERT INTO queue(kind,question,status,reason,proposed,citation,created) VALUES(?,?,?,?,?,?,?)",
                (kind, question, "open", reason, proposed, json.dumps(citation), time.time()),
            )
            self._audit("system", f"queued:{kind}", cur.lastrowid, {"question": question, "reason": reason})
            self.db.commit()
            return cur.lastrowid

    def queue(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT id,kind,question,status,reason,proposed,citation FROM queue ORDER BY id"
            ).fetchall()
        return [
            {
                "id": r[0],
                "kind": r[1],
                "question": r[2],
                "status": r[3],
                "reason": r[4],
                "proposed": r[5],
                "citation": json.loads(r[6]) if r[6] else None,
            }
            for r in rows
        ]

    def decide(
        self, item: int, action: str, value: str | None, note: str, reviewer: str, doc_id: str | None = None
    ) -> dict:
        with self.lock:
            row = self.db.execute(
                "SELECT kind,question,status,proposed,citation FROM queue WHERE id=?", (item,)
            ).fetchone()
            if not row:
                raise KeyError(item)
            kind, question, status, proposed, citation = row
            if status != "open":
                raise ValueError("already decided")
            cite = json.loads(citation) if citation else None
            if action == "correct":
                final, new_status = value, "corrected"
            else:
                final, new_status = proposed, "approved"
            self.db.execute("UPDATE queue SET status=? WHERE id=?", (new_status, item))
            self._audit(
                reviewer, action, item, {"question": question, "from": proposed, "to": final, "note": note}
            )
            case = None
            if kind == "abstained" and action == "approve":
                case = Case(f"x{item:03d}", question, None, None, "expert_feedback")
            elif action == "correct" and value:
                case = Case(
                    f"x{item:03d}", question, cite["doc_id"] if cite else doc_id, value, "expert_feedback"
                )
            if case:
                self.db.execute(
                    "INSERT OR IGNORE INTO cases VALUES(?,?,?,?,?,?)",
                    (case.id, case.question, case.doc, case.expect, case.doc_type, item),
                )
                self._audit("system", "eval-case-added", item, {"case": case.id, "expect": case.expect})
            self.db.commit()
            return {"id": item, "status": new_status, "final": final, "eval_case": case.id if case else None}

    def audit(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT id,ts,actor,action,item,detail FROM audit ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [
            {"id": r[0], "ts": r[1], "actor": r[2], "action": r[3], "item": r[4], "detail": json.loads(r[5])}
            for r in rows
        ]

    def extra_cases(self) -> tuple[Case, ...]:
        with self.lock:
            rows = self.db.execute("SELECT id,question,doc,expect,doc_type FROM cases ORDER BY id").fetchall()
        return tuple(Case(*r) for r in rows)
