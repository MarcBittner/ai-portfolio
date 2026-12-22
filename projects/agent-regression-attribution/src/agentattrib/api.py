from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .experiment import attribute, compare, resolve
from .feedback import CASES
from .harness import BASELINE, FACTORS, run_trial
from .tasks import TASKS

app = FastAPI(title="Agent regression attribution")
STATIC = Path(__file__).parent / "static"


class Experiment(BaseModel):
    candidate: dict[str, str]
    baseline: dict[str, str] = Field(default_factory=dict)
    trials: int = Field(default=5, ge=1, le=10)


class TraceRequest(BaseModel):
    config: dict[str, str]
    task: str
    trial: int = Field(ge=0, le=9)


def _config(overrides: dict[str, str]) -> dict:
    try:
        return resolve(overrides)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "tasks": len(TASKS)}


@app.get("/api/setup")
def setup() -> dict:
    return {"factors": FACTORS, "baseline": BASELINE, "cases": CASES}


@app.post("/api/compare")
def compare_route(body: Experiment) -> dict:
    return compare(_config(body.baseline), _config(body.candidate), body.trials)


@app.post("/api/attribute")
def attribute_route(body: Experiment) -> dict:
    return attribute(_config(body.baseline), _config(body.candidate), body.trials)


@app.post("/api/trace")
def trace_route(body: TraceRequest) -> dict:
    task = next((t for t in TASKS if t.id == body.task), None)
    if task is None:
        raise HTTPException(404, "unknown task")
    return run_trial(task, _config(body.config), body.trial).to_dict()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
