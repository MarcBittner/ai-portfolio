from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import engine
from .data import GATE_LABELS, PILOTS

app = FastAPI(title="Enterprise AI roadmap office")
STATIC = Path(__file__).parent / "static"


class Fix(BaseModel):
    pilot_id: str
    gates: list[str]
    budget_k: int = 900


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/board")
def board(budget_k: int = 900):
    return {"roadmap": engine.build_roadmap(budget_k=max(0, min(budget_k, 5000))), "metrics": engine.metrics_rollup(), "enablement": engine.enablement(), "governance": engine.governance(), "toolset": engine.consolidate(), "gate_labels": GATE_LABELS}


@app.post("/api/what-if")
def what_if(f: Fix):
    if f.pilot_id not in {p["id"] for p in PILOTS}:
        raise HTTPException(404, "unknown pilot")
    bad = [g for g in f.gates if g not in GATE_LABELS]
    if bad:
        raise HTTPException(422, f"unknown gate: {bad[0]}")
    return {"roadmap": engine.what_if(f.pilot_id, f.gates, max(0, min(f.budget_k, 5000)))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.exception_handler(Exception)
def boom(_, exc):
    return JSONResponse({"error": "internal"}, status_code=500)
