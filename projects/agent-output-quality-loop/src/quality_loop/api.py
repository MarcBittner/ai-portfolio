from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .checks import run_checks
from .engine import history, propose, score_rules
from .tasks import RULES, VERSIONS

app = FastAPI(title="agent-output-quality-loop")
PAGE = (Path(__file__).parent / "index.html").read_text()


class Proposal(BaseModel):
    base: str = "v4"
    remove: list[str] = Field(default_factory=list)
    add: list[str] = Field(default_factory=list)


class Review(BaseModel):
    source: str = Field(max_length=6000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/api/rules")
def rules():
    return {"rules": RULES, "versions": VERSIONS}


@app.get("/api/history")
def hist():
    return {"history": history()}


@app.get("/api/run/{version}")
def run(version: str):
    v = next((v for v in VERSIONS if v["id"] == version), None)
    if not v:
        raise HTTPException(404, "unknown version")
    return {"version": version, **score_rules(v["rules"])}


@app.post("/api/propose")
def prop(p: Proposal):
    if p.base not in {v["id"] for v in VERSIONS}:
        raise HTTPException(404, "unknown version")
    return propose(p.base, p.remove, p.add)


@app.post("/api/review")
def review(r: Review):
    f = run_checks(r.source)
    return {"findings": f, "verdict": "Looks good. The shared checks found nothing to raise." if not f else f"{len(f)} thing(s) to look at before this merges."}
