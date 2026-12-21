from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import pipeline

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=pipeline.build, args=(7,), daemon=True).start()
    yield


app = FastAPI(title="learned-planner-fallback-gate", lifespan=lifespan)


def _bundle(seed: int):
    return pipeline.build(seed)


def _split(split: str) -> str:
    if split not in pipeline.SPLITS:
        raise HTTPException(422, f"split must be one of {pipeline.SPLITS}")
    return split


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/pipeline")
def run_pipeline(seed: int = Query(7, ge=1, le=99)):
    """Generate fleet-log scenes, train the learned planner and the feasibility model, fit the confidence temperature."""
    b = _bundle(seed)
    return {"summary": b.summary, "offline": pipeline.offline_metrics(b)}


@app.get("/api/evaluate")
def evaluate(split: str = "fleet", tau: float = Query(0.8, ge=0, le=0.99), seed: int = Query(7, ge=1, le=99)):
    return pipeline.evaluate(_bundle(seed), _split(split), tau)


@app.get("/api/scene")
def scene(split: str = "fleet", index: int = Query(0, ge=0), tau: float = Query(0.8, ge=0, le=0.99), seed: int = Query(7, ge=1, le=99)):
    return pipeline.scene_view(_bundle(seed), _split(split), index, tau)


@app.get("/api/examples")
def examples(split: str = "fleet", tau: float = Query(0.8, ge=0, le=0.99), seed: int = Query(7, ge=1, le=99)):
    return pipeline.pick_examples(_bundle(seed), _split(split), tau)
