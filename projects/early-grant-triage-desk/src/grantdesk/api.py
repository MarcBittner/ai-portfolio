"""FastAPI service. Each visitor's marks and decisions are held in memory."""

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from grantdesk import reading, rules
from grantdesk.data import SEEDED

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 500
VISITORS: "OrderedDict[str, dict]" = OrderedDict()

app = FastAPI(title="Early grant triage desk")


def state_of(visitor: str) -> dict:
    key = visitor[:64]
    if key not in VISITORS:
        VISITORS[key] = {i: dict(s) for i, s in SEEDED.items()}
        while len(VISITORS) > MAX_VISITORS:
            VISITORS.popitem(last=False)
    VISITORS.move_to_end(key)
    return VISITORS[key]


def application(app_id: str) -> dict:
    if app_id not in rules.BY_ID:
        raise HTTPException(404, "unknown application")
    return rules.BY_ID[app_id]


class Marks(BaseModel):
    theory: int | None = Field(None, ge=1, le=5)
    team: int | None = Field(None, ge=1, le=5)
    need: int | None = Field(None, ge=1, le=5)
    downside: int | None = Field(None, ge=1, le=5)


class Decision(BaseModel):
    verdict: str
    reason: str = Field("", max_length=600)
    second: str = Field("", max_length=80)


def detail(app_id: str, state: dict) -> dict:
    a, s = application(app_id), state.get(app_id, {})
    return {**a, "due_in": rules.due_in(a), "marks": s, "score": rules.score(s),
            "second_needed": rules.needs_second(a, s)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/queue")
def get_queue(x_visitor_id: str = Header(default="")):
    return rules.queue(state_of(x_visitor_id))


@app.get("/api/applications/{app_id}")
def get_application(app_id: str, x_visitor_id: str = Header(default="")):
    return detail(app_id, state_of(x_visitor_id))


@app.post("/api/applications/{app_id}/read")
def read_application(app_id: str, x_visitor_id: str = Header(default="")):
    return reading.read(application(app_id)["text"], x_visitor_id)


@app.put("/api/applications/{app_id}/marks")
def put_marks(app_id: str, marks: Marks, x_visitor_id: str = Header(default="")):
    application(app_id)
    state = state_of(x_visitor_id)
    if state.get(app_id, {}).get("verdict"):
        raise HTTPException(409, "already decided; reopen it first")
    state[app_id] = marks.model_dump()
    return detail(app_id, state)


@app.post("/api/applications/{app_id}/decision")
def decide(app_id: str, d: Decision, x_visitor_id: str = Header(default="")):
    a = application(app_id)
    state = state_of(x_visitor_id)
    s = state.get(app_id, {})
    problem = rules.check_decision(a, s, d.verdict, d.reason, d.second)
    if problem:
        raise HTTPException(409, problem)
    state[app_id] = s | {"verdict": d.verdict, "reason": d.reason.strip(), "second": d.second.strip()}
    return detail(app_id, state)


@app.delete("/api/applications/{app_id}/decision")
def reopen(app_id: str, x_visitor_id: str = Header(default="")):
    application(app_id)
    state = state_of(x_visitor_id)
    for k in ("verdict", "reason", "second"):
        state.get(app_id, {}).pop(k, None)
    return detail(app_id, state)


@app.get("/api/shortlist")
def get_shortlist(budget: int = Query(600_000, ge=0, le=10_000_000), x_visitor_id: str = Header(default="")):
    return rules.shortlist(state_of(x_visitor_id), budget)


@app.get("/api/report")
def get_report(x_visitor_id: str = Header(default="")):
    return rules.report(state_of(x_visitor_id))


@app.post("/api/reset")
def reset(x_visitor_id: str = Header(default="")):
    VISITORS.pop(x_visitor_id[:64], None)
    return {"reset": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
