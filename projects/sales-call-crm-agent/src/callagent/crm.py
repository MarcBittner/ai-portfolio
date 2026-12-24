"""A small CRM with its own database, reached over HTTP like any other system the agent writes to.

Two things make it safe to write to: every field has a version, and every write carries a key that is applied once.
"""
import asyncio
import json
import os
import secrets
import sqlite3
import tempfile
from contextlib import closing, suppress
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import checks

DEALS = json.loads((Path(__file__).parent / "data" / "deals.json").read_text())
SET = [f for f in checks.FIELDS if f != "task"]
TOKEN = os.environ.get("CRM_TOKEN") or secrets.token_hex(16)
LOST_ANSWER_SECONDS = 2.0
app = FastAPI(openapi_url=None)


def folder() -> Path:
    p = Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "sales-call-crm-agent"
    p.mkdir(parents=True, exist_ok=True)
    return p


def connect() -> sqlite3.Connection:
    c = sqlite3.connect(folder() / "crm.db", timeout=5, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def init() -> None:
    with closing(connect()) as c:
        c.executescript("""PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS fields (book TEXT, deal TEXT, field TEXT, value TEXT, version INT, by TEXT,
            PRIMARY KEY (book, deal, field));
        CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, book TEXT, deal TEXT, title TEXT, due TEXT, by TEXT);
        CREATE TABLE IF NOT EXISTS keys (book TEXT, key TEXT, answer TEXT, PRIMARY KEY (book, key));""")


def fill(book: str) -> None:
    drop(book)
    with closing(connect()) as c:
        c.executemany("INSERT OR REPLACE INTO fields VALUES (?,?,?,?,1,'import')",
                      [(book, d["id"], f, d[f]) for d in DEALS for f in SET])


def drop(book: str) -> None:
    with closing(connect()) as c, suppress(sqlite3.OperationalError):
        c.execute("BEGIN IMMEDIATE")
        for t in ("fields", "tasks", "keys"):
            c.execute(f"DELETE FROM {t} WHERE book = ?", (book,))
        c.execute("COMMIT")


class Write(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    by: str = Field(max_length=40)
    field: str
    value: str = Field(max_length=200)
    title: str = Field(default="", max_length=200)
    if_version: int | None = None
    lose_answer: bool = False


def allowed(authorization: str) -> None:
    if not secrets.compare_digest(authorization.encode(), f"Bearer {TOKEN}".encode()):
        raise HTTPException(401, "The CRM needs the agent's token")


@app.get("/{book}/deals/{deal}")
async def read(book: str, deal: str, authorization: str = Header("")) -> dict:
    allowed(authorization)
    with closing(connect()) as c:
        rows = c.execute("SELECT field, value, version, by FROM fields WHERE book=? AND deal=?", (book, deal)).fetchall()
        tasks = c.execute("SELECT id, title, due, by FROM tasks WHERE book=? AND deal=? ORDER BY due", (book, deal)).fetchall()
    if not rows:
        raise HTTPException(404, "No such deal")
    return {"fields": {r["field"]: dict(r) for r in rows}, "tasks": [dict(t) for t in tasks]}


@app.post("/{book}/deals/{deal}")
async def write(book: str, deal: str, w: Write, authorization: str = Header("")) -> dict:
    allowed(authorization)
    with closing(connect()) as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            answer = _apply(c, book, deal, w)
            c.execute("COMMIT")
        except BaseException:
            c.execute("ROLLBACK")
            raise
    if w.lose_answer:
        await asyncio.sleep(LOST_ANSWER_SECONDS)
    return answer


def _apply(c: sqlite3.Connection, book: str, deal: str, w: Write) -> dict:
    if seen := c.execute("SELECT answer FROM keys WHERE book=? AND key=?", (book, w.key)).fetchone():
        return json.loads(seen["answer"]) | {"already": True}
    if w.field == "task":
        tid = c.execute("INSERT INTO tasks (book, deal, title, due, by) VALUES (?,?,?,?,?)",
                        (book, deal, w.title, w.value, w.by)).lastrowid
        answer = {"task": tid}
    else:
        if w.field not in SET or w.value in checks.CLOSED:
            raise HTTPException(403, "The agent's token may not write this")
        now = c.execute("SELECT value, version, by FROM fields WHERE book=? AND deal=? AND field=?",
                        (book, deal, w.field)).fetchone()
        if not now:
            raise HTTPException(404, "No such deal")
        if w.if_version is not None and w.if_version != now["version"]:
            raise HTTPException(409, {"value": now["value"], "version": now["version"], "by": now["by"]})
        c.execute("UPDATE fields SET value=?, version=version+1, by=? WHERE book=? AND deal=? AND field=?",
                  (w.value, w.by, book, deal, w.field))
        answer = {"version": now["version"] + 1}
    c.execute("INSERT INTO keys VALUES (?,?,?)", (book, w.key, json.dumps(answer)))
    return answer


@app.delete("/{book}/tasks/{task}")
async def remove_task(book: str, task: int, authorization: str = Header("")) -> dict:
    allowed(authorization)
    with closing(connect()) as c:
        return {"removed": c.execute("DELETE FROM tasks WHERE book=? AND id=?", (book, task)).rowcount}
