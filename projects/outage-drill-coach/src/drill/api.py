"""HTTP API and static page. Stateless: the browser keeps the learner's attempts."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import coach
from .scenarios import SCENARIOS

STATIC = Path(__file__).parent / "static"
Scenario = Literal["checkout", "disk", "retry"]
Habit = Literal["impact", "evidence", "cause", "action", "writeup"]


class Attempt(BaseModel):
    scenario: Scenario
    checked: list[str] = Field(max_length=20)
    cause: str = Field(max_length=20)
    action: str = Field(max_length=20)
    known: str = Field(default="", max_length=1000)
    change: str = Field(default="", max_length=1000)


class Past(BaseModel):
    scenario: Scenario
    missed: list[Habit] = Field(max_length=5)


class History(BaseModel):
    attempts: list[Past] = Field(min_length=1, max_length=30)


app = FastAPI(title="Outage drill coach")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    public = ("title", "page", "slo", "error_rate", "checks", "causes", "actions")
    return {k: {f: s[f] for f in public} | {"budget": coach.budget(s["slo"], s["error_rate"])} for k, s in SCENARIOS.items()}


@app.post("/api/review")
def review(body: Attempt) -> dict:
    s = SCENARIOS[body.scenario]
    if body.cause not in s["causes"] or body.action not in s["actions"]:
        raise HTTPException(422, "Pick a cause and a first action.")
    return coach.review(**body.model_dump())


@app.post("/api/plan")
def plan(body: History) -> dict:
    return coach.plan([a.model_dump() for a in body.attempts])


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
