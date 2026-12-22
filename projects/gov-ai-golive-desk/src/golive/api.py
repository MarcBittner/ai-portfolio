import copy
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import data, evals
from .brief import Facts, design
from .retrieval import answer
from .team import cover

app = FastAPI(title="Government AI go-live desk")
PAGE = Path(__file__).parent / "static" / "index.html"


def fresh() -> dict:
    state = {}
    for e in copy.deepcopy(data.ENGAGEMENTS):
        e["settings"] = {"min_score": 0.5, "current_only": False}
        e["record"] = []
        state[e["id"]] = e
    return state


STATE = fresh()


def get(eid: str) -> dict:
    if eid not in STATE:
        raise HTTPException(404, "No such engagement")
    return STATE[eid]


class Settings(BaseModel):
    min_score: float = Field(ge=0, le=10)
    current_only: bool


class Handover(BaseModel):
    monitoring: bool
    owner: bool
    runbook: bool
    human_review: bool
    trained: int = Field(ge=0, le=50)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class Lead(BaseModel):
    engineer: str


class Note(BaseModel):
    note: str = Field(default="", max_length=500)


def report(e: dict) -> evals.Report:
    return evals.run(e["docs"], e["cases"], **e["settings"])


def decision(e: dict) -> dict:
    h = e["handover"]
    r = report(e)
    checks = [
        ("Release test passes", r.passed,
         f"{r.answered_right}/{r.answerable} right answers, {r.refused_right}/{r.refusable} correct refusals"),
        ("Someone is watching it in production", h["monitoring"], "Monitoring and alerts switched on"),
        ("A government owner is named", h["owner"], "One officer accountable for the tool"),
        ("A runbook exists", h["runbook"], "How to update documents, restart and roll back"),
        ("Two government engineers can run it", h["trained"] >= 2, f"{h['trained']} trained so far"),
    ]
    if e["facts"]["decision"] == "entitlement":
        checks.append(("An officer signs every decision", h["human_review"], "The tool drafts and never decides"))
    items = [{"check": c, "ok": bool(ok), "detail": d} for c, ok, d in checks]
    return {"go": all(i["ok"] for i in items), "checks": items}


def view(e: dict) -> dict:
    keep = ("id", "country", "ministry", "title", "problem", "users", "facts", "handover", "settings", "record")
    return {**{k: e[k] for k in keep}, "brief": design(Facts(**e["facts"])).model_dump(), "decision": decision(e)}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/engagements")
def engagements():
    return [view(e) for e in STATE.values()]


@app.put("/api/engagements/{eid}/facts")
def set_facts(eid: str, facts: Facts):
    e = get(eid)
    e["facts"] = facts.model_dump()
    return view(e)


@app.put("/api/engagements/{eid}/handover")
def set_handover(eid: str, handover: Handover):
    e = get(eid)
    e["handover"] = handover.model_dump()
    return view(e)


@app.put("/api/engagements/{eid}/settings")
def set_settings(eid: str, settings: Settings):
    e = get(eid)
    e["settings"] = settings.model_dump()
    return view(e)


@app.get("/api/engagements/{eid}/evaluation")
def evaluation(eid: str) -> evals.Report:
    return report(get(eid))


@app.post("/api/engagements/{eid}/ask")
def ask(eid: str, q: Question):
    e = get(eid)
    return answer(q.question, e["docs"], **e["settings"])


@app.post("/api/engagements/{eid}/decision")
def record(eid: str, note: Note):
    e = get(eid)
    d = decision(e)
    e["record"] = [{
        "at": datetime.now(UTC).strftime("%d %b %Y %H:%M UTC"),
        "outcome": "Go live" if d["go"] else "Not yet",
        "open": [i["check"] for i in d["checks"] if not i["ok"]],
        "note": note.note,
    }, *e["record"]][:10]
    return view(e)


@app.get("/api/team")
def team():
    return cover(list(STATE.values()))


@app.put("/api/engagements/{eid}/lead")
def set_lead(eid: str, lead: Lead):
    e = get(eid)
    if lead.engineer not in {p["id"] for p in data.ENGINEERS}:
        raise HTTPException(422, "No such engineer")
    e["lead"] = lead.engineer
    return cover(list(STATE.values()))


@app.post("/api/reset")
def reset():
    STATE.clear()
    STATE.update(fresh())
    return {"status": "reset"}
