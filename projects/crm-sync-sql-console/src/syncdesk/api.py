from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, guard, sync

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="CRM sync SQL console")
_lock = threading.Lock()
_build_lock = threading.Lock()
SAMPLES = [
    {"title": "Accounts by 30-day API calls (join synced contacts to events)",
     "sql": "SELECT c.company, COUNT(DISTINCT c.email) AS people, COUNT(*) AS api_calls\nFROM events e JOIN contacts c ON c.email = e.email\n"
            "WHERE e.kind = 'api_call' AND e.day >= '2026-11-01'\nGROUP BY c.company ORDER BY api_calls DESC LIMIT 10"},
    {"title": "People in both CRMs (cross-source match on email)",
     "sql": "SELECT COUNT(*) AS in_both FROM (SELECT email FROM contacts GROUP BY email HAVING COUNT(DISTINCT source) = 2)"},
    {"title": "Weekly active contacts with a running total (window function)",
     "sql": "WITH w AS (SELECT strftime('%Y-%W', day) AS wk, COUNT(DISTINCT email) AS active FROM events GROUP BY wk)\n"
            "SELECT wk, active, SUM(active) OVER (ORDER BY wk) AS running FROM w ORDER BY wk DESC LIMIT 12"},
    {"title": "Synced contacts with no usage at all (churn candidates)",
     "sql": "SELECT c.source, COUNT(*) AS silent FROM contacts c LEFT JOIN events e ON e.email = c.email WHERE e.id IS NULL GROUP BY c.source"},
]


def db_path() -> str:
    path = os.environ.get("DB_PATH") or str(Path(tempfile.gettempdir()) / "syncdesk.db")
    with _build_lock:
        if not Path(path).exists():
            data.build(path + ".new")
            os.replace(path + ".new", path)
    return path


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(db_path(), check_same_thread=False)
    db.execute("PRAGMA busy_timeout=5000")
    return db


class SyncIn(BaseModel):
    source: str = Field(pattern="^(salesforce|hubspot)$")
    mode: str = Field(default="full", pattern="^(full|incremental)$")


class SqlIn(BaseModel):
    sql: str = Field(max_length=2000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    db = connect()
    try:
        return {
            "events": db.execute("SELECT COUNT(*) FROM events").fetchone()[0],
            "contacts": [dict(zip(("source", "n"), r, strict=True)) for r in db.execute("SELECT source, COUNT(*) FROM contacts GROUP BY source")],
            "runs": [dict(zip([c[0] for c in db.execute("SELECT * FROM sync_runs").description], r, strict=True))
                     for r in db.execute("SELECT * FROM sync_runs ORDER BY id DESC LIMIT 6")],
            "samples": SAMPLES,
        }
    finally:
        db.close()


@app.post("/api/sync")
def run_sync(body: SyncIn):
    with _lock:
        db = connect()
        try:
            return sync.run(db, body.source, body.mode, sleep=lambda s: __import__("time").sleep(min(s, 0.4)))
        finally:
            db.close()


@app.post("/api/sql")
def run_sql(body: SqlIn):
    db = connect()
    try:
        return guard.run_select(db, body.sql)
    except guard.Rejected as e:
        raise HTTPException(400, str(e)) from e
    finally:
        db.close()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
