from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import analyze, evaluate, events, llm
from .samples import MERCHANTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="merchant-integration-scoping-desk", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class AnalyzeIn(BaseModel):
    notes: str = Field(min_length=10, max_length=1500)
    events: list[dict] = Field(default_factory=list, max_length=200)
    order_totals: dict[str, int] = Field(default_factory=dict)
    use_model: bool = True


class BriefIn(BaseModel):
    result: dict


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "merchants": len(MERCHANTS)}


@app.get("/api/samples")
def samples() -> dict:
    return {"merchants": MERCHANTS}


@app.post("/api/analyze")
def analyze_(body: AnalyzeIn, request: Request) -> dict:
    bad = events.validate_shape(body.events)
    if bad:
        raise HTTPException(422, bad)
    return analyze.run(body.notes, body.events, body.order_totals, body.use_model, _visitor(request))


@app.post("/api/brief")
def brief(body: BriefIn, request: Request) -> dict:
    try:
        r = llm.brief(analyze.facts(body.result), _visitor(request))
    except (KeyError, TypeError, IndexError) as exc:
        raise HTTPException(422, "result is missing fields") from exc
    return {"text": r.text, "tier": r.tier, "label": r.label, "grounded": r.ok}


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
