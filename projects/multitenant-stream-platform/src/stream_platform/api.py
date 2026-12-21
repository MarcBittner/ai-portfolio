from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import engine, fit, iac

app = FastAPI(title="multitenant-stream-platform")
PAGE = (Path(__file__).parent / "index.html").read_text()


class Recovery(BaseModel):
    seed: int = Field(7, ge=0, le=10_000)
    crash_at: int = Field(230, ge=1, le=399)
    checkpoint_every: int = Field(50, ge=5, le=200)


class Capacity(BaseModel):
    burst: int = Field(400, ge=0, le=2000)
    isolation: bool = True


class Manifest(BaseModel):
    source: str = Field(max_length=8000)


class Traits(BaseModel):
    traits: dict[str, bool] = Field(default_factory=dict)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.post("/api/recovery")
def recovery(r: Recovery):
    return engine.recovery_demo(r.seed, r.crash_at, r.checkpoint_every)


@app.post("/api/capacity")
def capacity(c: Capacity):
    return engine.capacity_sim(c.burst, c.isolation)


@app.get("/api/sample-manifest")
def sample():
    return {"source": iac.SAMPLE}


@app.post("/api/plan")
def plan(m: Manifest):
    return iac.plan(m.source)


@app.get("/api/questions")
def questions():
    return [{"id": k, "text": v} for k, v in fit.QUESTIONS]


@app.post("/api/fit")
def decide(t: Traits):
    return fit.decide(t.traits)
