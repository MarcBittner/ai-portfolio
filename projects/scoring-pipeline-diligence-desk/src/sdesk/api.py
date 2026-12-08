from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import advisor, data, evalrun, llm, review

app = FastAPI(title="scoring-pipeline-diligence-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class ReviewReq(BaseModel):
    defects: list[str] = Field(default_factory=lambda: list(data.DEFECTS))
    seed: int = 7


def _defects(body: ReviewReq) -> frozenset[str]:
    bad = set(body.defects) - set(data.DEFECTS)
    if bad:
        raise HTTPException(422, f"unknown defects {sorted(bad)}; choose from {list(data.DEFECTS)}")
    if body.seed not in evalrun.SEEDS:
        raise HTTPException(422, f"seed must be one of {list(evalrun.SEEDS)}")
    return frozenset(body.defects)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/defects")
def defects() -> dict[str, Any]:
    return {"defects": list(data.DEFECTS)}


@app.post("/api/review")
def run_review(body: ReviewReq) -> dict[str, Any]:
    return review.review(_defects(body), body.seed)


@app.post("/api/brief")
def brief(body: ReviewReq, req: Request) -> dict[str, Any]:
    return advisor.write(review.review(_defects(body), body.seed), _visitor(req))


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return evalrun.stored()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
