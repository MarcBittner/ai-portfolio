from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Factory go-live readiness desk")
STATIC = Path(__file__).parent / "static"


class Applied(BaseModel):
    applied: list[str] = Field(default_factory=list, max_length=20)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/assess")
def assess(body: Applied):
    return core.assess(body.applied)


@app.get("/api/metrics")
def metrics():
    return core.metrics()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
