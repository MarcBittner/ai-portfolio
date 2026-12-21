from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import hygiene, observability, reliability
from .fleet import WORKLOADS

app = FastAPI(title="aks-agent-ops-hygiene-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/reliability")
def api_reliability() -> dict:
    return reliability.summary()


@app.get("/api/observability")
def api_observability() -> dict:
    return {"warnings": observability.warnings(), "usage": observability.usage()}


@app.get("/api/hygiene")
def api_hygiene(day: int = 0) -> dict:
    if not 0 <= day <= 120:
        raise HTTPException(422, "day must be 0..120")
    return hygiene.summary(day)


@app.get("/api/workloads/{wid}")
def api_workload(wid: str) -> dict:
    if wid not in {w["id"] for w in WORKLOADS}:
        raise HTTPException(404, f"unknown workload {wid}")
    row = next(r for r in reliability.scorecard() if r["id"] == wid)
    return {**row, "warnings": [w for w in observability.warnings() if w["workload"] == wid]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
