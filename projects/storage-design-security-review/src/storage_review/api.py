from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import SAMPLES
from .evaluate import run as run_eval
from .review import MAX_CHARS, review, summary_text
from .suggest import suggest

app = FastAPI(title="storage-design-security-review", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Req(BaseModel):
    doc: str = Field(min_length=1, max_length=MAX_CHARS)
    use_llm: bool = False


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/samples")
def samples() -> list[dict[str, str]]:
    return SAMPLES


@app.post("/api/review")
def review_ep(req: Req, request: Request) -> dict[str, Any]:
    r = review(req.doc)
    extra = suggest(r, _visitor(request)) if req.use_llm and llm.enabled() else None
    return {**r, "summary": summary_text(r), "suggestions": extra}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
