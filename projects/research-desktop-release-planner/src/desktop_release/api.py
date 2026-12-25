from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import delivery, sim, update

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Research desktop release planner")


class Rollout(BaseModel):
    start: Literal["06:00", "18:00", "22:00"] = "22:00"
    hours: int = Field(8, ge=4, le=12)
    parallel: int = Field(2, ge=1, le=4)
    spare: int = Field(1, ge=0, le=2)
    order: Literal["safe", "ticket"] = "safe"


class Team(BaseModel):
    platform: int = Field(2, ge=1, le=8)
    software: int = Field(2, ge=1, le=8)
    reliability: int = Field(50, ge=0, le=100)


class Note(BaseModel):
    rollout: Rollout = Rollout()
    team: Team = Team()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/rollout")
def rollout(body: Rollout) -> dict:
    return sim.rollout(**body.model_dump())


@app.post("/api/delivery")
def work(body: Team) -> dict:
    return delivery.plan(**body.model_dump())


@app.post("/api/update")
def note(body: Note, request: Request) -> dict:
    visitor = request.headers.get("cf-connecting-ip", "")
    return update.write(sim.rollout(**body.rollout.model_dump()), delivery.plan(**body.team.model_dump()), visitor)
