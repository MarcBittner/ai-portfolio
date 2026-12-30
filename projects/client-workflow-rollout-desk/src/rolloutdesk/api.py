from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm, reader, rollout
from .data import CATALOGUE, CLIENT, ORDERS, STEPS

app = FastAPI(title="client-workflow-rollout-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
Rule = Literal["cases", "two_numbers", "relative_date"]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class Step(BaseModel):
    id: str = Field(max_length=20)
    name: str = Field(max_length=80)
    input: Literal["structured", "free_text", "judgement"]
    per_week: int = Field(ge=0, le=100000)
    minutes: int = Field(ge=0, le=600)
    mistake: Literal["low", "high"]


class TriageReq(BaseModel):
    steps: list[Step] = Field(max_length=20)


class RunReq(BaseModel):
    rules: list[Rule] = []
    use_llm: bool = False


class ReadReq(RunReq):
    text: str = Field(min_length=1, max_length=400)


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    sku: str | None = None
    qty: int | None = None
    date: str | None = None


class RolloutReq(BaseModel):
    rules: list[Rule] = []
    decisions: dict[str, Decision] = Field(default={}, max_length=len(ORDERS))
    erp_mode: Literal["healthy", "lost_reply", "down_once"] = "lost_reply"


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/start")
def start() -> dict[str, Any]:
    return {"client": CLIENT, "steps": STEPS, "catalogue": CATALOGUE, "rules": reader.RULES,
            "erp_modes": rollout.ERP_MODES, "llm": llm.enabled()}


@app.post("/api/triage")
def triage(req: TriageReq) -> dict[str, Any]:
    return {"steps": [rollout.triage(s.model_dump()) for s in req.steps]}


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict[str, Any]:
    return rollout.run(set(req.rules), req.use_llm, _visitor(request))


@app.post("/api/read")
def read(req: ReadReq, request: Request) -> dict[str, Any]:
    got, source = reader.model_read({"you": req.text}, _visitor(request)) if req.use_llm else ({}, "pattern reader")
    out, why = reader.check(req.text, got.get("you") or reader.pattern_read(req.text), set(req.rules))
    return {"got": out, "why": why, "source": source}


@app.post("/api/rollout")
def go(req: RolloutReq) -> dict[str, Any]:
    try:
        return rollout.rollout(set(req.rules), {k: v.model_dump() for k, v in req.decisions.items()}, req.erp_mode)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
