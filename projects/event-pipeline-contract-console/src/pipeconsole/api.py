from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Event pipeline contract console")
AUDIT: deque = deque(maxlen=50)


class Check(BaseModel):
    events: list = Field(max_length=200)


class Decision(BaseModel):
    action: str
    approve: bool


def _pipeline(pid: str) -> dict:
    if pid not in engine.BY_ID:
        raise HTTPException(404, "unknown pipeline")
    return engine.BY_ID[pid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/pipelines")
def pipelines() -> dict:
    return {"pipelines": [engine.assess(p) for p in domain.PIPELINES], "actions": domain.ACTIONS}


@app.get("/api/pipelines/{pid}")
def pipeline(pid: str) -> dict:
    p = _pipeline(pid)
    return {**engine.assess(p), "schema": p["contract"], "sample": p["sample"]}


@app.post("/api/pipelines/{pid}/check")
def check(pid: str, body: Check) -> dict:
    p = _pipeline(pid)
    return engine.assess(p, body.events)


@app.post("/api/pipelines/{pid}/explain")
def explain(pid: str, request: Request) -> dict:
    p = _pipeline(pid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return engine.explain(engine.assess(p), visitor)


@app.post("/api/pipelines/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    a = engine.assess(_pipeline(pid))
    if body.action not in a["fixes"]:
        raise HTTPException(409, "the checks do not allow that action for this pipeline")
    entry = {"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "pipeline": a["title"],
             "action": body.action, "decision": "approved" if body.approve else "rejected",
             "effect": "simulated, nothing real changed"}
    AUDIT.appendleft(entry)
    return {"entry": entry, "log": list(AUDIT)[:5]}


@app.get("/api/eval")
def eval_report() -> dict:
    return engine.evaluate()
