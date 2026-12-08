from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import account, evaluate, llm
from .samples import ACCOUNTS, CONFIGS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="gateway-account-rollout-desk", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class ReviewIn(BaseModel):
    account_id: str
    config: str | None = Field(default=None, max_length=6000)
    use_model: bool = True


class UpdateIn(BaseModel):
    result: dict


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "accounts": len(ACCOUNTS)}


@app.get("/api/portfolio")
def portfolio() -> dict:
    return {"accounts": account.portfolio(), "configs": CONFIGS}


@app.post("/api/account")
def review(body: ReviewIn, request: Request) -> dict:
    if body.account_id not in CONFIGS:
        raise HTTPException(404, "unknown account")
    r = account.review(body.account_id, body.config, body.use_model, _visitor(request))
    if r.get("error"):
        raise HTTPException(422, r["error"])
    return r


@app.post("/api/update")
def update(body: UpdateIn, request: Request) -> dict:
    try:
        r = llm.narrate_update(account.update_facts(body.result), _visitor(request))
    except (KeyError, TypeError) as exc:
        raise HTTPException(422, "result is missing fields") from exc
    return {"text": r.text, "tier": r.tier, "label": r.label, "grounded": r.ok}


@app.get("/api/roadmap")
def roadmap() -> dict:
    return account.roadmap()


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
