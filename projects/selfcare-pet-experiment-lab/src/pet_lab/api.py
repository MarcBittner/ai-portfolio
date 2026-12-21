from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine
from .data import EXPERIMENTS

app = FastAPI(title="Self-care pet experiment lab", version="1")
STATIC = Path(__file__).parent / "static"
pets = engine.Pets()


class Event(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    user: str = Field(min_length=1, max_length=64)
    quest: Literal["checkin", "breathing", "gratitude"]


def _known(experiment_id: str) -> None:
    if experiment_id not in EXPERIMENTS:
        raise HTTPException(404, "unknown experiment")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/v1/experiments")
def experiments(n_per_arm: int = Query(2000, ge=100, le=40000)):
    return {"experiments": [engine.readout(e, n_per_arm) for e in EXPERIMENTS]}


@app.get("/api/v1/experiments/{experiment_id}")
def experiment(experiment_id: str, n_per_arm: int = Query(2000, ge=100, le=40000), seed: int = 7):
    _known(experiment_id)
    return {"readout": engine.readout(experiment_id, n_per_arm, seed), "checklist": engine.checklist(experiment_id)}


@app.get("/api/v1/assign")
def assign(user: str = Query(min_length=1, max_length=64), experiment: str = "reminder-tone"):
    _known(experiment)
    return {"user": user, "experiment": experiment, "variant": engine.bucket(user, experiment)}


@app.post("/api/v1/events")
def event(e: Event):
    return pets.event(e.event_id, e.user, e.quest)


@app.get("/api/v1/ideas")
def ideas():
    return {"ideas": engine.ranked_ideas()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.exception_handler(Exception)
def boom(_, exc):
    return JSONResponse({"error": "internal"}, status_code=500)
