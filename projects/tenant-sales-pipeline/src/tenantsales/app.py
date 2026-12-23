import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .engine import DuckEngine
from .pipeline import SCENARIOS, Pipeline

app = FastAPI(title="Tenant sales pipeline")
pipeline = Pipeline(DuckEngine())
lock = threading.Lock()


class Night(BaseModel):
    scenario: str = "clean"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def state():
    with lock:
        return pipeline.snapshot()


@app.post("/api/run")
def run(night: Night):
    if night.scenario not in SCENARIOS:
        raise HTTPException(422, "unknown scenario")
    with lock:
        pipeline.run(night.scenario)
        return pipeline.snapshot()


@app.post("/api/corrected")
def corrected():
    with lock:
        pipeline.load_corrected()
        return pipeline.snapshot()


@app.post("/api/reset")
def reset():
    with lock:
        pipeline.reset()
        return pipeline.snapshot()
