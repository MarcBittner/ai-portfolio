from __future__ import annotations

import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import engine, finder

app = FastAPI(title="Automation run desk")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, engine.Desk] = OrderedDict()
MAX_SESSIONS = 200


class SubmitIn(BaseModel):
    session: str = ""
    name: str = Field(min_length=1, max_length=60, pattern=r"\S")
    email: str = Field(max_length=100, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    message: str = Field(min_length=3, max_length=600, pattern=r"\S")
    fault: str = "none"


class ActIn(BaseModel):
    session: str
    run: str
    approve: bool = True
    fix_mapping: bool = False


class Task(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    per_week: int = Field(ge=1, le=2000)
    minutes: int = Field(ge=1, le=600)
    rule_share: int = Field(ge=0, le=100)
    risk: Literal["low", "high"]


class RankIn(BaseModel):
    tasks: list[Task] = Field(min_length=1, max_length=12)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/setup")
def setup() -> dict:
    return {"samples": engine.SAMPLES, "faults": engine.FAULTS, "tasks": finder.EXAMPLES}


def _answer(session: str, desk: engine.Desk, run: engine.Run) -> dict:
    return {"session": session, "run": run.id, **desk.view()}


@app.post("/api/submit")
def submit(body: SubmitIn) -> dict:
    session = body.session if body.session in SESSIONS else uuid.uuid4().hex
    desk = SESSIONS.setdefault(session, engine.Desk())
    SESSIONS.move_to_end(session)
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    try:
        run = desk.submit(body.name.strip(), body.email.strip(), body.message.strip(), body.fault)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return _answer(session, desk, run)


def _desk(session: str) -> engine.Desk:
    if session not in SESSIONS:
        raise HTTPException(404, "session: this visit expired. Press Start over.")
    return SESSIONS[session]


@app.post("/api/decide")
def decide(body: ActIn) -> dict:
    desk = _desk(body.session)
    try:
        return _answer(body.session, desk, desk.decide(body.run, body.approve))
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/replay")
def replay(body: ActIn) -> dict:
    desk = _desk(body.session)
    try:
        return _answer(body.session, desk, desk.replay(body.run, body.fix_mapping))
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/rank")
def rank(body: RankIn) -> dict:
    return {"tasks": finder.rank([t.model_dump() for t in body.tasks])}


@app.get("/runbook.txt", response_class=PlainTextResponse)
def runbook() -> str:
    faults = {
        "Same message twice": "Nothing to do. The second copy is ignored by its message id.",
        "CRM says 429": "Nothing to do. The step waits and tries again, up to 4 tries.",
        "CRM down": "After 4 tries the run is marked failed and kept. When the CRM answers, press Replay.",
        "Form field renamed": "The run fails at Map fields and names the fields it got. Fix the mapping, then Replay.",
        "Message not understood": "It goes to Support with no drafted reply.",
    }
    steps = "Receive, Map fields, Sort, CRM, Route, Draft, Approve, Send"
    rules = "\n".join(f"- {engine.LABELS[k]}: {v[1]}, {v[2]} priority, {'a person approves' if v[4] else 'sent alone only with an order number'}"
                      for k, v in engine.KINDS.items())
    fixes = "\n".join(f"- {k}: {v}" for k, v in faults.items())
    return f"RUNBOOK: inbox to CRM workflow (made-up shop)\n\nSteps: {steps}\n\nRouting\n{rules}\n\nWhen something goes wrong\n{fixes}\n"
