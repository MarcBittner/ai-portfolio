from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ask, data, evaluate
from .samples import GUIDED
from .semantic import METRICS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-site-ops-metrics-chat", docs_url=None, redoc_url=None)
DB = data.build()
_EVAL: dict = {}


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = True


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "practices": len(data.practices())}


@app.get("/api/samples")
def samples() -> dict:
    return {"guided": GUIDED, "metrics": {k: v["desc"] for k, v in METRICS.items()}}


@app.post("/api/ask")
def ask_(body: AskIn, request: Request) -> dict:
    return ask.answer(DB, body.question, body.use_model, _visitor(request))


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
