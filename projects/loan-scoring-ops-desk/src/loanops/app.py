from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from . import models, plan, release, serving

app = FastAPI(title="Loan scoring operations desk")
INDEX = Path(__file__).parent / "static" / "index.html"
models.trained()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/replay")
def replay(incident: str = Query("stream_lag", pattern="^(normal|stream_lag|partner_launch|big_model)$"),
           replicas: int = Query(2, ge=1, le=12), stale_guard: bool = False, champion_only: bool = False):
    return serving.replay(incident, replicas, stale_guard, champion_only)


@app.get("/api/release")
def gate(traffic_pct: int = Query(10, ge=1, le=100), replicas: int = Query(2, ge=1, le=12)):
    return release.gate(traffic_pct, replicas)


@app.get("/api/plan")
def quarter(incident: Annotated[list[str] | None, Query()] = None):
    return plan.quarter(incident or [])


@app.get("/")
def index():
    return FileResponse(INDEX)
