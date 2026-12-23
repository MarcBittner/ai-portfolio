from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, needs, plan
from .db import Store

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="AI workload territory planner")
db = Store()
NOTE_LIMIT = 60


class Sizing(BaseModel):
    units: int = Field(ge=1, le=100_000_000)
    price_per_credit: float = Field(default=3.0, gt=0, le=20)


class Check(BaseModel):
    key: str
    done: bool


class Note(BaseModel):
    account_id: str
    text: str = Field(min_length=10, max_length=2000)


def account(account_id: str) -> dict:
    found = db.rows("SELECT * FROM accounts WHERE id = ?", account_id)
    if not found:
        raise HTTPException(404, "No such account")
    return found[0]


def play(account_id: str, play_id: str) -> dict:
    account(account_id)
    for p in plan.plays_for(db, account_id):
        if p["id"] == play_id:
            return p
    raise HTTPException(404, "No such sales play")


def opportunity(account_id: str, play_id: str) -> dict:
    found = db.rows("SELECT * FROM opportunities WHERE account_id = ? AND play_id = ?", account_id, play_id)
    if not found:
        raise HTTPException(409, "Open the deal first")
    return found[0]


def deal(account_id: str, play_id: str) -> dict | None:
    found = db.rows("SELECT * FROM opportunities WHERE account_id = ? AND play_id = ?", account_id, play_id)
    if not found:
        return None
    o = found[0]
    names = {s["position"]: s["name"] for s in db.rows("SELECT * FROM stages")}
    nxt = o["stage"] + 1 if o["stage"] < 5 else None
    shown = [k for k in plan.CHECKS if k != "field_cto" or o["annual_value"] >= plan.FIELD_CTO_FROM]
    return {"stage": names[o["stage"]], "next_stage": names.get(nxt), "quarter": o["quarter"],
            "annual_value": o["annual_value"], "units": o["units"], "blockers": plan.missing_for(o, nxt) if nxt else [],
            "checks": [{"key": k, "label": plan.CHECKS[k], "done": bool(o[k])} for k in shown]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/territory")
def territory():
    return {"quarter": plan.quarter(db), "accounts": plan.targets(db),
            "sql": {"Target account list": plan.TARGET_SQL, "Pipeline by stage": plan.PIPELINE_SQL}}


@app.get("/api/accounts/{account_id}")
def account_view(account_id: str):
    a = account(account_id)
    plays = plan.plays_for(db, account_id)
    for p in plays:
        p["deal"] = deal(account_id, p["id"])
    return {"account": a, "plays": plays}


@app.post("/api/accounts/{account_id}/plays/{play_id}/size")
def size(account_id: str, play_id: str, body: Sizing):
    return plan.size(play(account_id, play_id), body.units, body.price_per_credit)


@app.post("/api/accounts/{account_id}/plays/{play_id}/deal")
def save_deal(account_id: str, play_id: str, body: Sizing):
    estimate = plan.size(play(account_id, play_id), body.units, body.price_per_credit)["annual_value"]
    db.run("INSERT INTO opportunities VALUES (?, ?, 1, ?, (SELECT quarter FROM settings), ?, 0, 0, 0, 0, 0, 0, 0) "
           "ON CONFLICT (account_id, play_id) DO UPDATE SET annual_value = excluded.annual_value, "
           "units = excluded.units", account_id, play_id, estimate, body.units)
    return deal(account_id, play_id)


@app.post("/api/accounts/{account_id}/plays/{play_id}/check")
def check(account_id: str, play_id: str, body: Check):
    if body.key not in plan.CHECKS:
        raise HTTPException(422, "Unknown check")
    opportunity(account_id, play_id)
    db.run(f"UPDATE opportunities SET {body.key} = ? WHERE account_id = ? AND play_id = ?",
           int(body.done), account_id, play_id)
    return deal(account_id, play_id)


@app.post("/api/accounts/{account_id}/plays/{play_id}/advance")
def advance(account_id: str, play_id: str):
    with db.lock:
        o = opportunity(account_id, play_id)
        if o["stage"] >= 5:
            raise HTTPException(409, "Already deployed")
        missing = plan.missing_for(o, o["stage"] + 1)
        if missing:
            raise HTTPException(409, "Not ready: " + "; ".join(missing))
        db.run("UPDATE opportunities SET stage = stage + 1 WHERE account_id = ? AND play_id = ?", account_id, play_id)
    return deal(account_id, play_id)


@app.post("/api/accounts/{account_id}/plays/{play_id}/brief")
def brief(account_id: str, play_id: str, body: Sizing, request: Request):
    a, p = account(account_id), play(account_id, play_id)
    amount = f"${plan.size(p, body.units, body.price_per_credit)['annual_value']:,.0f}"
    first = a["sponsor"].split()[0] if a["sponsor"] else "Hello"
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return ai.executive_brief(first, a["name"], p["name"], p["talking_point"], amount, p["proof"], visitor)


@app.get("/api/needs")
def customer_needs():
    return needs.roadmap(db)


@app.post("/api/needs")
def add_note(body: Note):
    account(body.account_id)
    if db.rows("SELECT COUNT(*) AS n FROM notes")[0]["n"] >= NOTE_LIMIT:
        raise HTTPException(409, "Note limit reached. Press Reset sample data.")
    db.run("INSERT INTO notes (account_id, text) VALUES (?, ?)", body.account_id, body.text)
    return {"read": [needs.classify(s) for s in needs.sentences(body.text)], **needs.roadmap(db)}


@app.get("/api/needs/brief.md", response_class=PlainTextResponse)
def needs_brief():
    return needs.brief_markdown(needs.roadmap(db))


@app.post("/api/reset")
def reset():
    db.reset()
    return {"status": "reset"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
