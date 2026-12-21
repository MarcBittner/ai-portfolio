from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, parser, plan
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="acceptance-criteria-test-planner", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class PlanIn(BaseModel):
    text: str = Field(min_length=20, max_length=8000)
    budget_hours: float | None = Field(default=None, ge=0, le=80)


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "samples": len(SAMPLES)}


@app.get("/api/samples")
def samples() -> list[dict]:
    return SAMPLES


@app.post("/api/plan")
def api_plan(body: PlanIn) -> dict:
    try:
        return plan.build_plan(body.text, body.budget_hours)
    except parser.ScopeError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/clarify")
def api_clarify(body: PlanIn, request: Request) -> dict:
    try:
        return plan.clarify(body.text, body.budget_hours, _visitor(request))
    except parser.ScopeError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
