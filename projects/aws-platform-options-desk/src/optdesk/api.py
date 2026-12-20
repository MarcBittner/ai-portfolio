from __future__ import annotations

import copy
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, llm
from .data import DECISIONS, RADAR

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="aws-platform-options-desk", docs_url=None, redoc_url=None)


class AnalyzeIn(BaseModel):
    decision_id: str | None = None
    decision: dict | None = None
    weights: dict[str, float] | None = None
    explain: bool = False
    visitor: str = Field(default="", max_length=64)


class RadarIn(BaseModel):
    id: str
    patch: dict[str, str | list[str]] = Field(default_factory=dict)


@app.exception_handler(engine.InputError)
async def _bad(_, exc: engine.InputError):
    return JSONResponse({"error": str(exc)}, status_code=422)


def _pick(body: AnalyzeIn) -> dict:
    if body.decision is not None:
        return body.decision
    for d in DECISIONS:
        if d["id"] == body.decision_id:
            return copy.deepcopy(d)
    raise engine.InputError("unknown decision")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/decisions")
def decisions():
    return [{"id": d["id"], "title": d["title"], "context": d["context"], "criteria": d["criteria"]} for d in DECISIONS]


@app.post("/api/analyze")
def analyze(body: AnalyzeIn):
    d = _pick(body)
    result = engine.analyze(d, body.weights)
    if body.explain:
        result["summary"] = llm.summarise(result, body.visitor)
    result["record"] = engine.decision_record(d, result)
    return result


@app.get("/api/radar")
def radar():
    return RADAR


@app.post("/api/radar/advance")
def radar_advance(body: RadarIn):
    item = next((copy.deepcopy(r) for r in RADAR if r["id"] == body.id), None)
    if item is None:
        raise engine.InputError("unknown radar item")
    item.update({k: v for k, v in body.patch.items() if k in {"owner", "pilot_scope", "exit_criterion", "security_review"}})
    res = engine.advance(item)
    res["item"] = item
    return res


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
