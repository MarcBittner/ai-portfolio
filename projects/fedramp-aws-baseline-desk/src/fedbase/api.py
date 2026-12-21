from __future__ import annotations

import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import controls, drift, scaffold
from .samples import DECLARED, LIVE, PLANS

app = FastAPI(title="FedRAMP AWS baseline desk")


class PlanIn(BaseModel):
    plan: dict


class AskIn(BaseModel):
    text: str = Field(min_length=3, max_length=300)


class DriftIn(BaseModel):
    declared: list[dict]
    live: list[dict]


def _guard(fn, *args):
    try:
        return fn(*args)
    except controls.BadInput as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict:
    return {"plans": {k: {"title": v["title"], "plan": copy.deepcopy(v["plan"])} for k, v in PLANS.items()}, "declared": DECLARED, "live": LIVE, "controls": controls.CONTROLS}


@app.post("/api/audit")
def audit(body: PlanIn) -> dict:
    if len(str(body.plan)) > 50_000:
        raise HTTPException(413, "plan too large for this demo")
    return _guard(controls.audit_plan, body.plan)


@app.post("/api/drift")
def drift_check(body: DriftIn) -> dict:
    if len(str(body.model_dump())) > 100_000:
        raise HTTPException(413, "snapshot too large for this demo")
    return _guard(drift.compare, body.declared, body.live)


@app.post("/api/request")
def request(body: AskIn) -> dict:
    req = scaffold.read_request(body.text)
    if req["refused"]:
        return {"request": req, "files": {}, "audit": None, "refusal": "Not created: the template has no setting for " + ", ".join(req["refused"]) + ". Ask Security for an exception."}
    return scaffold.render(req)
