from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .cost import Assumptions, compare
from .platform import DATASETS, ROLES, Platform

ACTIONS = ("activity", "sync", "replay", "build", "bad_rows", "quarantine", "rename_column", "map_column", "reset")

app = FastAPI(title="warehouse-publish-gate")
platform = Platform()


class Query(BaseModel):
    role: Literal[tuple(ROLES)]
    dataset: Literal[tuple(DATASETS)]


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "web" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    with platform.lock:
        return platform.state()


@app.post("/api/query")
def query(q: Query):
    with platform.lock:
        return {**platform.query(q.role, q.dataset), "state": platform.state()}


@app.post("/api/cost")
def cost(a: Assumptions):
    return compare(a)


@app.post("/api/actions/{name}")
def action(name: Literal[ACTIONS]):
    with platform.lock:
        getattr(platform, name)()
        return platform.state()
