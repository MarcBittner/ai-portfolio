from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ask, evaluate, metrics
from .data import INTAKE, SITES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="plant-fde-work-intake-board", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class ReportIn(BaseModel):
    text: str = Field(min_length=10, max_length=400)
    site: str = "ridgeline"
    use_model: bool = True


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "intake": len(INTAKE)}


@app.get("/api/backlog")
def backlog() -> dict:
    return ask.triage_backlog()


@app.post("/api/report")
def report(body: ReportIn, request: Request) -> dict:
    site = body.site if body.site in SITES else "ridgeline"
    return ask.read_report(body.text, site, body.use_model, _visitor(request))


@app.get("/api/shipped")
def shipped() -> list[dict]:
    return metrics.review_all()


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
