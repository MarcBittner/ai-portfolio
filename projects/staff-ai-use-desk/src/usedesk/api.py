import copy
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, llm

app = FastAPI(title="Staff AI Use Desk")
STATIC = Path(__file__).parent / "static"


def seed() -> dict:
    items = {}
    for r in copy.deepcopy(data.REQUESTS):
        rid = r["id"]
        r["reviews"] = {k: {"risk": risk, "reviewer": who, "note": note} for k, (risk, who, note) in data.SIGNED.get(rid, {}).items()}
        r["weeks"] = [dict(zip(("week", "users", "uses", "minutes_saved", "checked", "needed_fix", "confidence"), w, strict=True)) for w in data.PILOTS.get(rid, [])]
        r["adopted"] = rid == "donor-thanks"
        items[rid] = r
    return items


# One sandbox per browser, so one visitor's edits are not shown to another.
SESSIONS: dict[str, dict] = {}


def board(request: Request) -> dict:
    sid = request.headers.get("x-sandbox", "")[:64] or "shared"
    if sid not in SESSIONS:
        while len(SESSIONS) >= 200:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = seed()
    return SESSIONS[sid]


def item(request: Request, rid: str) -> dict:
    r = board(request).get(rid)
    if not r:
        raise HTTPException(404, "no such request")
    return r


def view(r: dict) -> dict:
    return {**r, "hours_per_month": engine.hours_per_month(r), "blockers": engine.blockers(r["reviews"]),
            "stage": engine.stage(r["reviews"], r["weeks"], r["people"], r["adopted"]),
            "decision": engine.decision(r["weeks"], r["people"])}


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def get_board(request: Request):
    rows = sorted((view(r) for r in board(request).values()), key=lambda r: -r["hours_per_month"])
    return {"requests": rows, "checks": [{"key": k, "label": label, "question": q} for k, label, q in data.CHECKS]}


@app.post("/api/reset")
def reset(request: Request):
    board(request).clear()
    board(request).update(seed())
    return {"ok": True}


class NewRequest(BaseModel):
    team: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=4, max_length=80)
    task: str = Field(min_length=4, max_length=400)
    people: int = Field(ge=1, le=500)
    runs: int = Field(ge=1, le=1000)
    minutes: int = Field(ge=1, le=480)


@app.post("/api/requests")
def add_request(body: NewRequest, request: Request):
    b = board(request)
    if len(b) >= 30:
        raise HTTPException(409, "This sandbox is full. Press Reset sample data.")
    base = re.sub(r"[^a-z0-9]+", "-", body.title.lower()).strip("-") or "request"
    rid, n = base, 2
    while rid in b:
        rid, n = f"{base}-{n}", n + 1
    b[rid] = {**body.model_dump(), "id": rid, "scripture": False, "sample": "", "prompt": "", "reviews": {}, "weeks": [], "adopted": False}
    return view(b[rid])


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@app.post("/api/screen")
def screen(body: Text):
    return engine.screen(body.text)


@app.post("/api/requests/{rid}/try")
def try_prompt(rid: str, body: Text, request: Request):
    r = item(request, rid)
    s = engine.screen(body.text)
    out = {"screen": s, "answer": None, "by": None}
    if s["verdict"] == "stop":
        out["by"] = "Nothing was sent to a model."
        return out
    system = r["prompt"] or f"Help a staff member with this task: {r['task']} Be short. Do not invent facts."
    if r["scripture"]:
        system += " Never write new Scripture wording."
    try:
        got = llm.chat(system, s["safe_text"], visitor=request.headers.get("x-sandbox", "")[:64], max_tokens=220, timeout=60)
        out.update(answer=got["text"], by=f"Draft by {got['label'] or got['model'] or got['tier']}. A person checks it before use.")
    except llm.GatewayUnavailable:
        out["by"] = "No model answered just now. The screened copy above is what would have been sent."
    return out


class Review(BaseModel):
    check: str
    risk: str
    reviewer: str = Field(min_length=2, max_length=60)
    note: str = Field(default="", max_length=300)


@app.post("/api/requests/{rid}/review")
def review(rid: str, body: Review, request: Request):
    r = item(request, rid)
    if body.check not in engine.CHECK_KEYS or body.risk not in engine.RISKS:
        raise HTTPException(422, "unknown check or risk")
    if not body.reviewer.strip():
        raise HTTPException(422, "A reviewer name is required.")
    r["reviews"][body.check] = {"risk": body.risk, "reviewer": body.reviewer.strip(), "note": body.note.strip()}
    return view(r)


class Week(BaseModel):
    users: int = Field(ge=0, le=500)
    uses: int = Field(ge=0, le=100000)
    minutes_saved: int = Field(ge=0, le=480)
    checked: int = Field(ge=0, le=100000)
    needed_fix: int = Field(ge=0, le=100000)
    confidence: float = Field(ge=1, le=5)


@app.post("/api/requests/{rid}/week")
def log_week(rid: str, body: Week, request: Request):
    r = item(request, rid)
    if engine.blockers(r["reviews"]):
        raise HTTPException(409, "Finish the five risk checks before logging pilot weeks.")
    if body.needed_fix > body.checked or body.checked > body.uses or body.users > r["people"]:
        raise HTTPException(422, "Check the numbers: fixes cannot exceed checked, checked cannot exceed uses, users cannot exceed the team.")
    if len(r["weeks"]) >= 26:
        raise HTTPException(409, "This pilot has 26 weeks logged.")
    r["weeks"].append({"week": len(r["weeks"]) + 1, **body.model_dump()})
    return view(r)


@app.post("/api/requests/{rid}/adopt")
def adopt(rid: str, request: Request):
    r = item(request, rid)
    if engine.blockers(r["reviews"]) or engine.decision(r["weeks"], r["people"])["call"] != "Continue":
        raise HTTPException(409, "Only a reviewed pilot whose latest week says Continue can move to everyday use.")
    r["adopted"] = True
    return view(r)


def totals(rows: list[dict]) -> dict:
    live = [r for r in rows if r["weeks"]]
    return {"requests": len(rows),
            "waiting_review": sum(r["stage"] == "Review" for r in rows),
            "piloting": sum(r["stage"] == "Pilot" for r in rows),
            "everyday": sum(r["stage"] == "Everyday use" for r in rows),
            "people_using": sum(r["weeks"][-1]["users"] for r in live),
            "hours_saved_last_week": round(sum(r["weeks"][-1]["uses"] * r["weeks"][-1]["minutes_saved"] for r in live) / 60, 1)}


def next_step(r: dict) -> str:
    if r["stage"] == "Review":
        return f"Get {len(r['blockers'])} risk check(s) signed before anyone pilots it."
    return {"Continue": "Keep it going and share the prompt with other teams.", "Change": "Hold office hours with the team, fix the prompt, log another week.",
            "Stop": "End the pilot and write down why.", "No data": "Log the first pilot week."}[r["decision"]["call"]]


@app.get("/api/report")
def report(request: Request):
    rows = [view(r) for r in board(request).values()]
    return {"totals": totals(rows), "rows": [{"team": r["team"], "title": r["title"], "stage": r["stage"], "call": r["decision"]["call"],
                                              "why": r["decision"]["why"], "next": next_step(r)} for r in rows]}
