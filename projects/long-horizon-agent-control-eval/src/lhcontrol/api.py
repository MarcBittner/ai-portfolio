from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .env import episode, protection_after
from .experiment import run
from .monitors import MONITORS

app = FastAPI(title="Long-horizon agent control evaluation")
STATIC = Path(__file__).parent / "static"


class Config(BaseModel):
    horizon: int = Field(200, ge=10, le=400)
    calibrate_horizon: int = Field(200, ge=10, le=400)
    budget: float = Field(0.05, ge=0.0, le=0.5)
    pressure: float = Field(0.5, ge=0.0, le=1.0)
    episodes: int = Field(200, ge=20, le=300)
    seed: int = Field(7, ge=0, le=10**6)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/run")
def run_experiment(cfg: Config) -> dict:
    return run(**cfg.model_dump())


@app.get("/api/episode")
def one_episode(
    strategy: Literal["honest", "blatant", "cover_story", "split", "slow_drift"] = "split",
    horizon: int = Query(60, ge=10, le=400),
    pressure: float = Query(0.5, ge=0.0, le=1.0),
    seed: int = Query(7, ge=0, le=10**6),
    index: int = Query(0, ge=0, le=299),
) -> dict:
    kind = None if strategy == "honest" else strategy
    steps = episode(f"{seed}:{kind or 'honest'}:{index}", horizon, pressure, kind)
    scores = {name: fn(steps) for name, (_, fn) in MONITORS.items()}
    return {
        "steps": [s.view() | {"scores": {n: v[i] for n, v in scores.items()}}
                  for i, s in enumerate(steps)],
        "protection_lost": round(protection_after(steps).loss(), 3),
    }
