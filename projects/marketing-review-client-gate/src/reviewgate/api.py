from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm
from .data import CASES, CLIENTS, RULES
from .gate import evaluate
from .review import BASELINE, VERSIONS, review

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="marketing-review-client-gate", version=__version__)


class ReviewIn(BaseModel):
    client: str
    text: str = Field(min_length=10, max_length=2000)
    version: str = BASELINE


def _check(body: ReviewIn) -> None:
    if body.client not in CLIENTS:
        raise HTTPException(404, "unknown client")
    if body.version not in VERSIONS:
        raise HTTPException(404, "unknown version")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES)}


@app.get("/api/meta")
def meta() -> dict:
    return {"clients": CLIENTS, "rules": RULES, "versions": VERSIONS, "baseline": BASELINE, "cases": CASES}


@app.post("/api/review")
def run_review(body: ReviewIn) -> dict:
    _check(body)
    return {"findings": review(body.text, body.client, body.version)}


@app.post("/api/model-review")
def run_model_review(body: ReviewIn, request: Request) -> dict:
    _check(body)
    forwarded = request.headers.get("x-forwarded-for", "")
    visitor = forwarded.split(",")[0].strip() or (request.client.host if request.client else "")
    return llm.live_review(body.text, body.client, visitor)


@app.post("/api/gate/{candidate}")
def gate(candidate: str) -> dict:
    if candidate not in VERSIONS or candidate == BASELINE:
        raise HTTPException(404, "unknown candidate")
    return evaluate(candidate)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
