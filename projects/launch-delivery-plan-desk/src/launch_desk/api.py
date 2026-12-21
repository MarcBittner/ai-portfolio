from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import SAMPLES
from .plan import as_dict, build
from .review import assess, narrative

app = FastAPI(title="launch-delivery-plan-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class PlanReq(BaseModel):
    plan: str = Field(max_length=8000)


class ReviewReq(BaseModel):
    plan: str = Field(max_length=8000)
    updates: str = Field(default="", max_length=8000)
    week: int = Field(default=1, ge=0, le=104)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return SAMPLES


@app.post("/api/plan")
def plan(req: PlanReq) -> dict:
    return as_dict(build(req.plan))


@app.post("/api/review")
def review(req: ReviewReq) -> dict:
    p = build(req.plan)
    if p.problems:
        return {"committable": False, "problems": p.problems}
    a = assess(p, req.updates, req.week)
    a["committable"] = True
    a["summary_en"] = narrative(a, "en")
    a["summary_es"] = narrative(a, "es")
    return a
