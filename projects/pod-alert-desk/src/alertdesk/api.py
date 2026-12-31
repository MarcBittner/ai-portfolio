"""HTTP API and static page. Stateless: the browser keeps the visitor's actions."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, notes, triage

STATIC = Path(__file__).parent / "static"
Action = Literal["rollback", "restart", "scale", "memory", "escalate", "tune"]


class Act(BaseModel):
    action: Action


class Update(BaseModel):
    impact: str = Field(default="", max_length=1000)
    done: str = Field(default="", max_length=1000)
    next_update: str = Field(default="", max_length=40)
    actions: list[Action] = Field(default=[], max_length=20)


class Rule(BaseModel):
    threshold: int = Field(ge=1, le=99)
    readings: int = Field(ge=1, le=12)


app = FastAPI(title="Pod alert desk")


def find(alert_id):
    for a in data.ALERTS:
        if a["id"] == alert_id:
            return a
    raise HTTPException(404, "no such alert")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    return {"alerts": [{**a, "logs": [triage.redact(line) for line in a["logs"]]} for a in data.ALERTS], "actions": triage.ACTIONS}


@app.get("/api/alerts/{alert_id}/diagnosis")
def diagnosis(alert_id: str) -> dict:
    return triage.diagnose(find(alert_id))


@app.post("/api/alerts/{alert_id}/act")
def act(alert_id: str, body: Act) -> dict:
    return triage.act(find(alert_id), body.action)


@app.post("/api/alerts/{alert_id}/update")
def update(alert_id: str, body: Update) -> dict:
    return notes.update(find(alert_id), body.impact, body.done, body.next_update, body.actions)


@app.post("/api/replay")
def replay(body: Rule) -> dict:
    return notes.replay(body.threshold, body.readings)


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
