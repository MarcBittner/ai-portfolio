from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, plan, profile, s3store
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="object-storage-workload-validator", docs_url=None, redoc_url=None)
app.include_router(s3store.router)
_EVAL: dict = {}


class BriefIn(BaseModel):
    text: str = Field(min_length=20, max_length=1500)
    use_model: bool = True


class ProfileIn(BaseModel):
    pattern: str
    capacity_tb: float = Field(ge=0, le=1e6)
    avg_object_mb: float = Field(ge=0, le=1e6)
    peak_gbps: float = Field(default=0, ge=0, le=1e5)
    retention_days: int = Field(default=0, ge=0)
    restore_hours: int = Field(default=0, ge=0)
    restore_tb: float = Field(default=0, ge=0)
    growth_pct: int = Field(default=30, ge=0, le=1000)
    migration: bool = False
    source: str = ""
    features: list[str] = Field(default_factory=list, max_length=12)
    tools: list[str] = Field(default_factory=list, max_length=12)
    evidence: dict[str, str] = Field(default_factory=dict)


def _profile(p: ProfileIn) -> profile.Profile:
    if p.pattern not in profile.PATTERNS or any(f not in profile.FEATURES for f in p.features):
        raise HTTPException(422, "unknown pattern or feature")
    return profile.Profile(**p.model_dump())


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "samples": len(SAMPLES)}


@app.get("/api/samples")
def samples() -> list[dict]:
    return SAMPLES


@app.get("/api/endpoint")
def endpoint() -> dict:
    return {"supported": s3store.SUPPORTED, "not_implemented": s3store.NOT_IMPLEMENTED}


@app.post("/api/analyze")
def analyze(body: BriefIn, request: Request) -> dict:
    return plan.analyze(body.text, _visitor(request), body.use_model)


@app.post("/api/validate")
def validate(body: ProfileIn) -> dict:
    return plan.validate(os.environ.get("S3_VALIDATE_ENDPOINT") or f"http://127.0.0.1:{os.environ.get('PORT', '8080')}/s3", _profile(body))


class HandoverIn(BaseModel):
    profile: ProfileIn
    rows: list[dict] = Field(max_length=20)


@app.post("/api/handover")
def handover(body: HandoverIn, request: Request) -> dict:
    prof = _profile(body.profile)
    try:
        rows = [{"id": str(r["id"]), "status": str(r["status"]), "kind": str(r["kind"])} for r in body.rows]
    except KeyError as exc:
        raise HTTPException(422, "bad row") from exc
    r = llm.narrate(plan.facts(prof.as_dict(), rows), _visitor(request))
    return {"text": r.text, "tier": r.tier, "label": r.label, "grounded": r.ok}


@app.get("/api/eval")
def eval_() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
