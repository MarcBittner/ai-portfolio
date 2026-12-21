from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import pipeline

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Holdings feed incremental lab")
PIPE = pipeline.Pipeline()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    return PIPE.state()


@app.post("/api/batch/{n}")
def run_batch(n: int) -> dict:
    if n not in (1, 2, 3):
        raise HTTPException(404, "batches are 1, 2 and 3")
    return PIPE.run_batch(n)


@app.post("/api/reset")
def reset() -> dict:
    PIPE.reset()
    return PIPE.state()


@app.get("/api/lineage")
def lineage(portfolio: str, security_id: str) -> dict:
    return PIPE.lineage(portfolio, security_id)


@app.get("/api/review")
def review() -> dict:
    return pipeline.review()
