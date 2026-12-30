import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import sim

app = FastAPI(title="Media queue capacity planner", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
busy = threading.BoundedSemaphore(2)


class Settings(BaseModel):
    profile: Literal["evening", "launch", "steady"] = "evening"
    peak_jobs_per_hour: int = Field(1800, ge=10, le=20000)
    job_seconds: int = Field(90, ge=10, le=1800)
    jobs_per_pod: int = Field(2, ge=1, le=32)
    min_pods: int = Field(2, ge=0, le=200)
    max_pods: int = Field(40, ge=1, le=500)
    target_jobs_per_pod: int = Field(8, ge=1, le=200)
    pod_start_seconds: int = Field(180, ge=0, le=1800)
    spot_percent: int = Field(80, ge=0, le=100)
    reclaim_percent: int = Field(50, ge=0, le=100)
    visibility_timeout_seconds: int = Field(30, ge=10, le=43200)
    wait_goal_seconds: int = Field(120, ge=10, le=3600)
    monthly_budget: int = Field(12000, ge=0, le=10_000_000)


def run(s: dict) -> dict:
    if s["min_pods"] > s["max_pods"]:
        raise HTTPException(422, "min_pods: must not be above max_pods")
    r = sim.simulate(s)
    return {"result": r, "findings": sim.findings(s, r), "keda": sim.keda_yaml(s), "terraform": sim.terraform(s)}


def limited(fn):
    if not busy.acquire(timeout=20):
        raise HTTPException(503, "busy, try again")
    try:
        return fn()
    finally:
        busy.release()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/run")
def run_day(body: Settings):
    return limited(lambda: run(body.model_dump()))


@app.post("/api/cheapest")
def find_cheapest(body: Settings):
    s = body.model_dump()
    if s["min_pods"] > s["max_pods"]:
        raise HTTPException(422, "min_pods: must not be above max_pods")
    found = limited(lambda: sim.cheapest(s))
    return {"found": found}
