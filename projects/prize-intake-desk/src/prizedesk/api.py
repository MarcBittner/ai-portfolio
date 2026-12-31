"""FastAPI service. Each visitor's edits and scores are held in memory."""

from collections import OrderedDict
from copy import deepcopy
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from prizedesk import rules
from prizedesk.data import JUDGE, PRIZE, RULES, SUBMISSIONS

STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 500
VISITORS: "OrderedDict[str, dict]" = OrderedDict()

app = FastAPI(title="Prize intake desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def state_of(visitor: str) -> dict:
    key = visitor[:64]
    if key not in VISITORS:
        VISITORS[key] = {"subs": deepcopy(SUBMISSIONS), "scores": {}}
        while len(VISITORS) > MAX_VISITORS:
            VISITORS.popitem(last=False)
    VISITORS.move_to_end(key)
    return VISITORS[key]


def submission(state: dict, sid: str) -> dict:
    if sid not in state["subs"]:
        raise HTTPException(404, "unknown submission")
    return state["subs"][sid]


def view(state: dict, sid: str) -> dict:
    sub = submission(state, sid)
    return {"id": sid, **sub, "findings": rules.screen(sub), "suggested": rules.suggest(sub["summary"]),
            "mentors": rules.match(sub), "recused": JUDGE["recused"].get(sid, ""),
            "final": state["scores"].get(sid)}


class Edit(BaseModel):
    lead: str = Field(max_length=80)
    members: int = Field(ge=1, le=50)
    litres: float = Field(ge=0, le=1_000_000)
    kwh: float = Field(ge=0, le=1000)
    days: int = Field(ge=0, le=3650)
    summary: str = Field(min_length=1, max_length=4000)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class Score(BaseModel):
    evidence: int = Field(ge=1, le=5)
    cost: int = Field(ge=1, le=5)
    reach: int = Field(ge=1, le=5)
    note: str = Field("", max_length=600)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/desk")
def desk(x_visitor_id: str = Header(default="")):
    state = state_of(x_visitor_id)
    return {"prize": PRIZE, "judge": JUDGE["name"], "rules": [{"id": i, "title": t, "text": x} for i, t, x, _ in RULES],
            "submissions": [view(state, sid) for sid in state["subs"]]}


@app.put("/api/submissions/{sid}")
def edit(sid: str, e: Edit, x_visitor_id: str = Header(default="")):
    state = state_of(x_visitor_id)
    submission(state, sid).update(e.model_dump())
    state["scores"].pop(sid, None)
    return view(state, sid)


@app.post("/api/ask")
def ask(q: Question):
    return rules.ask(q.question)


@app.post("/api/submissions/{sid}/score")
def score(sid: str, s: Score, x_visitor_id: str = Header(default="")):
    state = state_of(x_visitor_id)
    sub = submission(state, sid)
    if sid in JUDGE["recused"]:
        raise HTTPException(409, "You are recused from this team.")
    if any(f["state"] == "fail" for f in rules.screen(sub)):
        raise HTTPException(409, "This submission fails a rule. Staff decide on it before any judge scores it.")
    scores = s.model_dump(exclude={"note"})
    problem = rules.check_score(sub, scores, s.note)
    if problem:
        raise HTTPException(409, problem)
    state["scores"][sid] = {**scores, "note": s.note.strip(), "total": sum(scores.values())}
    return view(state, sid)


@app.post("/api/reset")
def reset(x_visitor_id: str = Header(default="")):
    VISITORS.pop(x_visitor_id[:64], None)
    return {"reset": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
