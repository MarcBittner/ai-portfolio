from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .sources import HubSpot, RateLimit, Salesforce
from .sync import run_sync
from .warehouse import CANNED, connect, run_select

app = FastAPI(title="crm-warehouse-sync-lab")
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()
_state: dict = {}


def _reset() -> None:
    _state.update(db=connect(), sf=Salesforce(), hs=HubSpot())


_reset()


class SyncIn(BaseModel):
    full: bool = False
    throttle_every: int = 0
    change: int = 0


class SqlIn(BaseModel):
    sql: str


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/queries")
def queries() -> dict:
    return CANNED


@app.post("/api/reset")
def reset() -> dict:
    with _lock:
        _reset()
    return {"ok": True}


@app.post("/api/sync")
def sync(body: SyncIn) -> dict:
    with _lock:
        sf, hs = _state["sf"], _state["hs"]
        sf.limit = RateLimit(every=body.throttle_every)
        hs.limit = RateLimit(every=body.throttle_every)
        if body.change:
            sf.touch(body.change)
            hs.touch(body.change)
        return run_sync(_state["db"], sf, hs, body.full)


@app.get("/api/log")
def log() -> dict:
    with _lock:
        cur = _state["db"].execute("SELECT * FROM sync_log ORDER BY run DESC, source")
        return {"columns": [c[0] for c in cur.description], "rows": [list(r) for r in cur.fetchall()]}


@app.post("/api/sql")
def sql(body: SqlIn) -> dict:
    with _lock:
        try:
            return run_select(_state["db"], body.sql)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
