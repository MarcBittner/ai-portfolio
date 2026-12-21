from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core
from .data import CAPABILITIES

app = FastAPI(title="layered-defense-rollout-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Step(BaseModel):
    cap: str = Field(max_length=40)
    stack: str = Field(max_length=40)


class State(BaseModel):
    applied: list[Step] = Field(default_factory=list, max_length=100)


def _applied(body: State) -> list[dict]:
    return [s.model_dump() for s in body.applied]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/capabilities")
def capabilities() -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "layer": c["layer"]} for c in CAPABILITIES]


@app.post("/api/state")
def state(body: State) -> dict:
    return core.state(_applied(body))


@app.get("/api/rollout/{cap_id}")
def rollout(cap_id: str) -> dict:
    if cap_id not in core.CAP:
        raise HTTPException(404, "unknown capability")
    plan = core.rollout(cap_id)
    ready = [p for p in plan if p["state"] == "ready"]
    return {"cap": cap_id, "name": core.CAP[cap_id]["name"], "plan": plan,
            "ready": len(ready), "wrapper": sum(1 for p in plan if p["state"] == "needs a wrapper"),
            "parallel_days": max((p["days"] for p in ready), default=0),
            "serial_days": sum(p["days"] for p in ready)}


@app.post("/api/brief")
def brief(body: State) -> dict:
    return core.brief(_applied(body))
