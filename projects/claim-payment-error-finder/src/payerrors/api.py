from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import sql
from .build import build, data_dir
from .note import hold_notice
from .store import Store

app = FastAPI(title="claim-payment-error-finder")
STATIC = Path(__file__).parent / "static"
CAPACITY = Query(200, ge=10, le=1500)


@lru_cache(maxsize=1)
def store() -> Store:
    folder = data_dir()
    if not (folder / "model.joblib").exists():
        build(folder)
    return Store(folder)


class Decision(BaseModel):
    action: Literal["stop", "pay"]


class Query_(BaseModel):
    sql: str = Field(min_length=1, max_length=4000)


def claim_or_404(claim_id: str) -> dict:
    claim = store().detail(claim_id)
    if not claim:
        raise HTTPException(404, "No such claim in the batch awaiting payment")
    return claim


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "claims": len(store().claims)}


@app.get("/api/queue")
def queue(capacity: int = CAPACITY, cost: float = Query(12, ge=0, le=500), unflagged: bool = False):
    return store().queue(capacity, cost, unflagged)


@app.get("/api/claims/{claim_id}")
def claim(claim_id: str):
    return claim_or_404(claim_id)


@app.post("/api/claims/{claim_id}/decision")
def decide(claim_id: str, decision: Decision):
    claim_or_404(claim_id)
    store().decisions[claim_id] = decision.action
    return claim_or_404(claim_id)


@app.post("/api/claims/{claim_id}/notice")
def notice(claim_id: str):
    return hold_notice(claim_or_404(claim_id))


@app.post("/api/reset")
def reset():
    store().decisions.clear()
    return {"ok": True}


@app.get("/api/check")
def check(capacity: int = CAPACITY):
    return store().check(capacity)


@app.get("/api/leakage")
def leakage(capacity: int = CAPACITY):
    return store().leakage(capacity)


@app.get("/api/sql/saved")
def saved():
    return [{"name": name, "sql": text.strip()} for name, text in sql.SAVED.items()]


@app.post("/api/sql")
def run(q: Query_):
    try:
        return sql.run_readonly(store().db, q.sql)
    except sql.QueryError as e:
        raise HTTPException(422, str(e)) from e
