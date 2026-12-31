from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import BY_ID, REQUESTS

app = FastAPI(title="Business systems roadmap desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Limits(BaseModel):
    budget_k: int = Field(1000, ge=0, le=3000)
    leads: int = Field(3, ge=1, le=8)
    launch_q: int = Field(6, ge=1, le=7)
    reclaim: bool = False
    dropped: list[str] = Field(default_factory=list, max_length=len(REQUESTS))


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/plan")
def make_plan(x: Limits):
    p = engine.plan(x.budget_k, x.leads, x.launch_q, x.reclaim, {d for d in x.dropped if d in BY_ID})
    return {**p, "brief": engine.brief(p), "items": REQUESTS}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
