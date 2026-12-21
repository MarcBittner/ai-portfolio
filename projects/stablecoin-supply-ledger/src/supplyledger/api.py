from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .feed import FINALITY
from .service import FIELDS, State

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="stablecoin-supply-ledger", docs_url=None, redoc_url=None)
state = State()
lock = threading.Lock()


class RunIn(BaseModel):
    replays: bool = True
    reorgs: bool = True
    late: bool = True


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/run")
def run(body: RunIn) -> dict:
    with lock:
        return state.run(body.replays, body.reorgs, body.late)


@app.get("/api/summary")
def summary() -> dict:
    return state.summary


@app.get("/v1/supply")
def supply_v1() -> dict:
    return {"version": "v1", "data": state.supply_v1()}


@app.get("/v2/supply")
def supply_v2() -> dict:
    return {"version": "v2", "data": state.supply_v2()}


@app.get("/v1/holders")
def holders(chain: str | None = None) -> dict:
    if chain is not None and chain not in FINALITY:
        raise HTTPException(404, f"unknown chain {chain}")
    return {"version": "v1", "data": state.ledger.holders(chain)}


@app.get("/v1/yield")
def yield_v1() -> dict:
    return {"version": "v1", "data": state.yield_v1()}


@app.get("/v1/contract")
def contract_v1() -> dict:
    return {"version": "v1", "datasets": FIELDS["v1"], "policy": "fields are never removed or retyped in v1"}


@app.get("/v2/contract")
def contract_v2() -> dict:
    v1 = FIELDS["v1"]["supply"]
    added = [f for f in FIELDS["v2"]["supply"] if f not in v1]
    return {"version": "v2", "datasets": FIELDS["v2"], "added_over_v1": {"supply": added}}
