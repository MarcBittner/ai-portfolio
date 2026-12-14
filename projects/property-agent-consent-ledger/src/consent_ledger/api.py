from __future__ import annotations

import copy
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="property-agent-consent-ledger")
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
RUNS: dict[str, dict] = {}
MAX_RUNS = 200


class RunIn(BaseModel):
    scenario: str = Field(max_length=30)
    actor: str | None = Field(default=None, max_length=20)


class StepIn(BaseModel):
    step: int | None = None


def get(rid: str) -> dict:
    run = RUNS.get(rid)
    if run is None:
        raise HTTPException(404, "unknown run")
    return run


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text()


@app.get("/api/config")
def config() -> dict:
    return {"users": core.USERS, "scenarios": core.SCENARIOS}


@app.post("/api/run")
def run(body: RunIn) -> dict:
    if body.scenario not in core.SCENARIOS or (body.actor and body.actor not in core.USERS):
        raise HTTPException(400, "unknown scenario or user")
    with LOCK:
        if len(RUNS) >= MAX_RUNS:
            RUNS.pop(next(iter(RUNS)))
        r = core.new_run(body.scenario, body.actor)
        RUNS[r["id"]] = r
        return core.public(r)


@app.get("/api/run/{rid}")
def show(rid: str) -> dict:
    return core.public(get(rid))


@app.post("/api/run/{rid}/approve")
def approve(rid: str, body: StepIn) -> dict:
    with LOCK:
        return core.public(core.approve(get(rid), body.step))


@app.post("/api/run/{rid}/resume")
def resume(rid: str) -> dict:
    with LOCK:
        return core.public(core.advance(get(rid)))


@app.post("/api/run/{rid}/undo")
def undo(rid: str, body: StepIn) -> dict:
    with LOCK:
        try:
            return core.public(core.undo(get(rid), body.step if body.step is not None else -1))
        except (ValueError, IndexError) as e:
            raise HTTPException(400, str(e)) from e


@app.post("/api/run/{rid}/tamper")
def tamper(rid: str) -> dict:
    log = copy.deepcopy(get(rid)["audit"])
    if len(log) < 2:
        raise HTTPException(400, "nothing to edit yet")
    log[1]["tool"] = "edited-after-the-fact"
    return {"verify": core.verify(log), "edited_entry": 2}


@app.get("/api/eval")
def evaluate() -> dict:
    rows = core.evaluate()
    return {"cases": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows)}
