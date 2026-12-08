from __future__ import annotations

import functools
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm
from .agent import Agent
from .audit import AuditLog
from .brief import BriefDesk
from .warehouse import SCHEMA, build

app = FastAPI(title="marketing-data-agent", version="0.1.0")
_wh = build()
_audit = AuditLog()
_agent = Agent(_wh, _audit)
_desk = BriefDesk(_wh, _audit)
_STATIC = Path(__file__).parent / "static"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    mode: str = "auto"
    inject: str = ""


class OverrideIn(BaseModel):
    question: str = Field(max_length=300)
    metric: str
    dimension: str = ""
    filters: dict[str, str] = {}
    opted_in: bool = False


class BriefIn(BaseModel):
    audience: dict[str, str] = {}
    mode: str = "offline"


class DecideIn(BaseModel):
    approve: bool
    reviewer: str = Field(default="reviewer", max_length=40)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": llm.configured()}


@app.get("/")
def index():
    return FileResponse(_STATIC / "index.html")


@app.get("/api/schema")
def schema():
    return {"tables": SCHEMA, "customers": len(_wh.raw["customers"]),
            "sends": len(_wh.raw["sends"]), "gateway": llm.configured()}


@app.post("/api/ask")
def ask(body: AskIn, req: Request):
    if body.mode not in ("auto", "offline"):
        raise HTTPException(422, "mode must be auto or offline")
    if body.inject not in ("", "bad_sql", "peek_sql", "bad_narration"):
        raise HTTPException(422, "unknown inject")
    return _agent.ask(body.question, body.mode, body.inject, _visitor(req)).as_dict()


@app.post("/api/override")
def override(body: OverrideIn, req: Request):
    return _agent.ask(body.question or "override", "offline", "", _visitor(req), override={
        "metric": body.metric, "dimension": body.dimension, "filters": body.filters,
        "opted_in": body.opted_in}).as_dict()


@app.post("/api/brief")
def brief(body: BriefIn, req: Request):
    try:
        return _desk.propose(body.audience, _visitor(req), body.mode == "auto").__dict__
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/brief/{brief_id}/decide")
def decide(brief_id: int, body: DecideIn):
    try:
        return _desk.decide(brief_id, body.approve, body.reviewer).__dict__
    except KeyError as e:
        raise HTTPException(404, "no such brief") from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/audit")
def audit():
    return {"entries": _audit.entries[-60:][::-1]}


@functools.lru_cache(maxsize=1)
def _eval():
    return evaluate.run()


@app.get("/api/eval")
def eval_report():
    return _eval()
