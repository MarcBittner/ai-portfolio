from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evalrun, llm, probes, questionnaire, review

app = FastAPI(title="sponsor-saas-soc2-readiness-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class ReviewReq(BaseModel):
    defects: list[str] = Field(default_factory=lambda: list(probes.DEFECTS))
    seed: int = 7


class AskReq(ReviewReq):
    question_id: str | None = None
    text: str | None = Field(default=None, max_length=300)


def _defects(body: ReviewReq) -> frozenset[str]:
    bad = set(body.defects) - set(probes.DEFECTS)
    if bad:
        raise HTTPException(422, f"unknown defects {sorted(bad)}; choose from {list(probes.DEFECTS)}")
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
    return {"defects": list(probes.DEFECTS), "questions": questionnaire.QUESTIONS}


@app.post("/api/review")
def run_review(body: ReviewReq) -> dict[str, Any]:
    return review.review(_defects(body), body.seed)


@app.post("/api/answer")
def answer(body: AskReq, req: Request) -> dict[str, Any]:
    rev = review.review(_defects(body), body.seed)
    if body.question_id:
        q = questionnaire.question_by_id(body.question_id)
        if q is None:
            raise HTTPException(422, "unknown question_id")
        return questionnaire.answer(q["text"], q["controls"], rev, _visitor(req))
    if not body.text or not body.text.strip():
        raise HTTPException(422, "give question_id or text")
    return questionnaire.answer(body.text.strip(), questionnaire.match(body.text), rev, _visitor(req))


@app.get("/api/eval")
def eval_report() -> dict[str, Any]:
    return evalrun.stored()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
