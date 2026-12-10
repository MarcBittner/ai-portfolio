from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, llm, reviews
from .data import FLYERS, flyer_text
from .evaluate import evaluate
from .rules import RULES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="fund-flyer-claim-review", version=__version__)


class SubmitIn(BaseModel):
    flyer: str | None = None
    text: str = Field(default="", max_length=3000)


class DecisionIn(BaseModel):
    action: str
    reviewer: str = Field(min_length=2, max_length=60)
    text: str = Field(default="", max_length=600)
    reason: str = Field(default="", max_length=600)


class ApproveIn(BaseModel):
    reviewer: str = Field(min_length=2, max_length=60)


@app.exception_handler(reviews.Refused)
def refused(_: Request, exc: reviews.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


def _find(review_id: str) -> dict:
    try:
        return reviews.get(review_id)
    except KeyError:
        raise HTTPException(404, "This review has expired. Open the flyer again.") from None


def _view(review: dict) -> dict:
    return {**review, "audit_intact": reviews.verify_audit(review["audit"])}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/meta")
def meta() -> dict:
    return {"rules": RULES, "flyers": {k: v["title"] for k, v in FLYERS.items()}}


@app.post("/api/reviews")
def submit(body: SubmitIn) -> dict:
    if body.flyer:
        if body.flyer not in FLYERS:
            raise HTTPException(404, "unknown flyer")
        return _view(reviews.create(FLYERS[body.flyer]["title"], flyer_text(body.flyer)))
    if len(body.text.strip()) < 10:
        raise HTTPException(422, "Paste at least one sentence.")
    return _view(reviews.create("Your flyer", body.text))


@app.get("/api/reviews/{review_id}")
def read(review_id: str) -> dict:
    return _view(_find(review_id))


@app.post("/api/reviews/{review_id}/claims/{n}/decision")
def decide(review_id: str, n: int, body: DecisionIn) -> dict:
    _find(review_id)
    return _view(reviews.decide(review_id, n, body.action, body.reviewer, body.text, body.reason))


@app.post("/api/reviews/{review_id}/claims/{n}/propose")
def propose(review_id: str, n: int, request: Request) -> dict:
    review = _find(review_id)
    if not 0 <= n < len(review["claims"]) or not review["claims"][n]["findings"]:
        raise HTTPException(404, "not a flagged claim")
    forwarded = request.headers.get("x-forwarded-for", "")
    visitor = forwarded.split(",")[0].strip() or (request.client.host if request.client else "")
    return llm.propose(review, n, visitor)


@app.post("/api/reviews/{review_id}/approve")
def approve(review_id: str, body: ApproveIn) -> dict:
    _find(review_id)
    try:
        return _view(reviews.approve(review_id, body.reviewer))
    except reviews.Refused as e:
        return JSONResponse({"detail": str(e), "review": _view(reviews.get(review_id))}, status_code=409)


@app.get("/api/eval")
def run_eval() -> dict:
    return evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
