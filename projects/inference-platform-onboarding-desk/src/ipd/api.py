from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, nodes, plan
from .samples import APPLICATIONS, HOSTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="inference-platform-onboarding-desk", docs_url=None, redoc_url=None)
_EVAL: dict = {}


class ApplicationIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    company: str = Field(min_length=1, max_length=80)
    use_case: str = Field(min_length=10, max_length=600)
    card_country: str = Field(min_length=2, max_length=2)
    ip_country: str = Field(min_length=2, max_length=2)
    prepaid_card: bool = False
    accounts_on_card: int = Field(default=1, ge=1, le=100)
    gpus_requested: int = Field(default=1, ge=1, le=512)
    gpu_hours_prepay_usd: float = Field(default=0, ge=0, le=1e7)
    evidence_site: bool = True


class ReviewIn(BaseModel):
    application: ApplicationIn
    use_model: bool = True


class NodeIn(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


class SummaryIn(BaseModel):
    kind: str
    result: dict


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "applications": len(APPLICATIONS), "hosts": len(HOSTS)}


@app.get("/api/samples")
def samples() -> dict:
    return {"applications": APPLICATIONS, "hosts": HOSTS}


@app.post("/api/review")
def review(body: ReviewIn, request: Request) -> dict:
    return plan.review(body.application.model_dump(), _visitor(request), body.use_model)


@app.post("/api/node")
def node(body: NodeIn) -> dict:
    return nodes.admit(body.text)


@app.post("/api/summary")
def summary(body: SummaryIn, request: Request) -> dict:
    try:
        if body.kind == "review":
            r = llm.narrate_review(plan.review_facts(body.result), _visitor(request))
        elif body.kind == "node":
            r = llm.narrate_node(plan.node_facts(body.result), _visitor(request))
        else:
            raise HTTPException(422, "kind must be review or node")
    except KeyError as exc:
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
