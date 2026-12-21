from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import lifecycle
from .data import REQUESTS
from .scope import get_request, scope

app = FastAPI(title="shift-feature-delivery-desk")
STATIC = Path(__file__).parent / "static"


class Observed(BaseModel):
    metric: float
    guardrail: float


class Project(BaseModel):
    name: str = Field(max_length=80)
    request: str
    stage: str
    owner: str = Field(max_length=60)
    design_reviewed: bool
    rollback: bool
    flag: bool
    tests_pass: bool
    done: list[str] = Field(max_length=20)
    rollout_pct: int = Field(ge=0, le=100)
    observed: Observed | None = None


class ScopeIn(BaseModel):
    request: str
    budget_days: int = Field(ge=1, le=60)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/requests")
def requests() -> list[dict]:
    return REQUESTS


@app.post("/api/scope")
def do_scope(b: ScopeIn) -> dict:
    req = get_request(b.request)
    if req is None:
        raise HTTPException(404, "unknown request")
    return scope(req, b.budget_days)


@app.post("/api/advance")
def advance(p: Project) -> dict:
    return lifecycle.advance(p.model_dump())


@app.post("/api/decide")
def decide(p: Project) -> dict:
    return lifecycle.decide(p.model_dump())


@app.get("/api/board")
def board() -> list[dict]:
    return lifecycle.board()
