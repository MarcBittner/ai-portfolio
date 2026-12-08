"""Review queue, audit trail and approved-answer library (SQLite, rebuilt on restart)."""
import os
import sqlite3
import threading
import time

PATH = os.environ.get("SQA_DB", "/tmp/sqa.sqlite")
MAX_OPEN = 100
_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init(reset: bool = False) -> None:
    with _lock, _conn() as c:
        if reset:
            for t in ("queue", "audit", "library"):
                c.execute(f"DROP TABLE IF EXISTS {t}")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY, question TEXT, status TEXT, reason TEXT,
          draft TEXT, source TEXT, state TEXT DEFAULT 'open', created REAL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL, queue_id INTEGER, action TEXT,
          before TEXT, after TEXT);
        CREATE TABLE IF NOT EXISTS library(id TEXT PRIMARY KEY, question TEXT, answer TEXT, approved TEXT,
          source TEXT);
        """)


def enqueue(question: str, status: str, reason: str, draft: str, source: str | None) -> int:
    with _lock, _conn() as c:
        row = c.execute("SELECT id FROM queue WHERE state='open' AND lower(question)=lower(?)",
                        (question,)).fetchone()
        if row:
            return row["id"]
        if c.execute("SELECT count(*) FROM queue WHERE state='open'").fetchone()[0] >= MAX_OPEN:
            c.execute("DELETE FROM queue WHERE id=(SELECT min(id) FROM queue WHERE state='open')")
        return c.execute("INSERT INTO queue(question,status,reason,draft,source,created) VALUES(?,?,?,?,?,?)",
                         (question, status, reason, draft, source, time.time())).lastrowid


def open_items() -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM queue WHERE state='open' ORDER BY id")]


def resolve(qid: int, action: str, text: str, approved: str) -> dict | None:
    with _lock, _conn() as c:
        row = c.execute("SELECT * FROM queue WHERE id=? AND state='open'", (qid,)).fetchone()
        if not row:
            return None
        before = row["draft"] or ""
        final = {"approve": before, "correct": text, "reject": ""}[action]
        c.execute("UPDATE queue SET state=? WHERE id=?", ("resolved:" + action, qid))
        c.execute("INSERT INTO audit(ts,queue_id,action,before,after) VALUES(?,?,?,?,?)",
                  (time.time(), qid, action, before, final))
        if action != "reject" and final:
            c.execute("INSERT OR REPLACE INTO library VALUES(?,?,?,?,?)",
                      (f"h-{qid}", row["question"], final, approved, row["source"]))
        return {"id": qid, "action": action, "after": final}


def audit() -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT a.*, q.question FROM audit a JOIN queue q ON q.id=a.queue_id ORDER BY a.id DESC LIMIT 50")]


def library() -> list[dict]:
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM library")]

