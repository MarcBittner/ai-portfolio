from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import BY_ID, INITIATIVES

app = FastAPI(title="Modernization roadmap sequencer")
STATIC = Path(__file__).parent / "static"


class Limits(BaseModel):
    budget_k: int = Field(900, ge=0, le=5000)
    team: int = Field(4, ge=1, le=20)
    hires_per_year: int = Field(1, ge=0, le=8)
    assessment_q: int = Field(6, ge=1, le=11)
    dropped: list[str] = Field(default_factory=list, max_length=len(INITIATIVES))


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/plan")
def make_plan(x: Limits):
    p = engine.plan(x.budget_k, x.team, x.hires_per_year, x.assessment_q, {d for d in x.dropped if d in BY_ID})
    return {**p, "brief": engine.brief(p, x.budget_k, x.assessment_q), "items": INITIATIVES}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
