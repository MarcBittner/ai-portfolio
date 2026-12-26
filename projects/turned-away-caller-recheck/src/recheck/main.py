"""HTTP layer. The server keeps no visitor data: each request carries the visitor's own answers and decisions."""
import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model
from .calls import DESK, LABEL_WHY, LABELS, PAST, REASONS, RULES, Call, own_call
from .judge import OPTIONS, BadAnswer, judge, nice
from .plan import make_plan
from .reader import FIELDS, check_reading, fill_gaps, masked_lines, read_with_rules
from .score import tally

SAMPLE_DAY = date(2026, 12, 28)
MAX_TEXT, MAX_LINES = 20_000, 400
Answers = dict[str, str]
app = FastAPI(title="Turned-away caller recheck")


class Refused(Exception):
    def __init__(self, message: str):
        self.message = message


@app.exception_handler(Refused)
def _refused(_: Request, e: Refused):
    return JSONResponse({"message": e.message}, 422)


@app.exception_handler(BadAnswer)
def _bad_answer(_: Request, e: BadAnswer):
    return JSONResponse({"message": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def _invalid(_: Request, e: RequestValidationError):
    if e.errors()[0]["type"] == "json_invalid":
        return JSONResponse({"message": "The request is not valid JSON."}, 422)
    where = " ".join(str(p).replace("_", " ") for p in e.errors()[0]["loc"][1:]) or "request"
    return JSONResponse({"message": f"Check the {where}: the date, number or text there cannot be used."}, 422)


@app.exception_handler(404)
def _not_found(request: Request, _: Exception):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"message": "No such address."}, 404)
    return RedirectResponse("/", 302)


class Own(BaseModel):
    text: str = ""
    reason: Literal["too_old", "at_fault", "has_lawyer", "no_injury"] = "too_old"
    state: str = ""
    born: date | None = None
    called: date = SAMPLE_DAY
    caller: str = Field("", max_length=120)


class Which(BaseModel):
    call_id: str | None = None
    own: Own | None = None


class Check(Which):
    as_of: date = SAMPLE_DAY
    answers: Answers = {}
    reading: list | None = Field(None, max_length=60)


class Desk(BaseModel):
    as_of: date = SAMPLE_DAY
    per_day: int = Field(4, ge=1, le=50)
    prep_days: int = Field(7, ge=0, le=60)
    answers: dict[str, Answers] = {}
    readings: dict[str, list] = Field({}, max_length=60)
    decisions: dict[str, Literal["callback", "lawyer", "keep"]] = {}


class Score(BaseModel):
    readings: dict[str, list] = Field({}, max_length=60)
    allowed_misses: int = Field(0, ge=0, le=40)
    minutes: int = Field(12, ge=1, le=120)


def _day(d: date) -> date:
    if not 2000 <= d.year <= 2100:
        raise Refused("Pick a date between 2000 and 2100.")
    return d


def _find(w: Which) -> Call:
    if w.call_id:
        call = DESK.get(w.call_id) or PAST.get(w.call_id)
        if not call:
            raise Refused("There is no call with that number.")
        return call
    if not w.own or not w.own.text.strip():
        raise Refused("Paste a transcript first.")
    if len(w.own.text) > MAX_TEXT:
        raise Refused(f"That transcript is too long. The limit is {MAX_TEXT:,} characters.")
    o = w.own
    call = own_call(o.text, o.reason, o.state, o.born, _day(o.called), o.caller)
    if len(call.lines) > MAX_LINES:
        raise Refused(f"That transcript is too long. The limit is {MAX_LINES} lines.")
    if all(ln.agent for ln in call.lines):
        raise Refused("No line in this transcript is spoken by the caller. Start those lines with \"C:\" or \"Caller:\".")
    return call


def _read(call: Call, reading) -> tuple[list, list]:
    if reading is None:
        return read_with_rules(call), []
    kept, refused = check_reading(call, reading)
    return fill_gaps(call, kept), refused


def _note(call: Call, got: dict) -> str:
    """What the person calling back needs, and no more of the caller's health story than that."""
    who = f"{call.caller} ({call.phone})" if call.phone else call.caller or "Caller"
    lines = [f"Call back: {who}", f"Turned down as: {REASONS[call.reason]}", f"Why again: {got['why']}"]
    if got["due"]:
        due = nice(date.fromisoformat(got["due"]))
        lines.append(f"Deadline may already be running out. Treat {due} as the last day." if got["due_now"] or got["ask"]
                     else f"Deadline: {due}, {got['days_left']} days left.")
    if got["ask"]:
        lines.append(f"Ask first: {got['ask']['question']}")
    lines += got["also_ask"]
    lines.append("Do not promise the caller a case. A lawyer confirms the date before anything is signed.")
    return "\n".join(lines)


def _bad_reading(call: Call) -> list[dict]:
    """A made-up faulty model answer for the reader to run through the check: an invented date, the agent's words, a stretch."""
    caller = next(ln for ln in call.lines if not ln.agent)
    agent = next((ln for ln in call.lines if ln.agent), caller)
    return [{"field": "when", "line": caller.n, "quote": "June 1, 2019"},
            {"field": "lawyer", "line": agent.n, "quote": agent.text[:80]},
            {"field": "age", "line": caller.n, "quote": caller.text[:80]}]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    def show(c: Call):
        return {"id": c.id, "called": c.called, "caller": c.caller, "phone": c.phone, "born": c.born, "form_state": c.form_state,
                "reason": c.reason, "rep_note": c.rep_note,
                "lines": [{"n": ln.n, "agent": ln.agent, "text": ln.text} for ln in c.lines]}
    return {"sample_day": SAMPLE_DAY, "model_connected": model.connected(), "reasons": REASONS, "rules": RULES,
            "options": OPTIONS,
            "desk": [show(c) for c in DESK.values()],
            "past": [show(c) | {"label": LABELS[c.id], "label_why": LABEL_WHY[c.id]} for c in PAST.values()]}


@app.post("/api/desk")
def desk(b: Desk):
    _day(b.as_of)
    rows, to_plan = [], []
    for call in DESK.values():
        found, _ = _read(call, b.readings.get(call.id))
        got = judge(call, found, b.answers.get(call.id, {}), b.as_of)
        decision = b.decisions.get(call.id)
        rows.append({k: got[k] for k in ("id", "verdict", "why", "due", "due_now", "days_left", "ask")} | {
            "caller": call.caller, "reason": REASONS[call.reason], "rep_note": call.rep_note, "decision": decision})
        wanted = decision == "callback" or (decision is None and got["verdict"] in ("callback", "ask"))
        if wanted:
            to_plan.append(rows[-1])
    rank = {"callback": 0, "ask": 0, "lawyer": 1, "declined": 2}
    rows.sort(key=lambda r: (rank[r["verdict"]], not r["due_now"], r["due"] or "", r["id"]))
    counts = {v: sum(r["verdict"] == v for r in rows) for v in rank} | {"calls": len(rows)}
    return {"rows": rows, "counts": counts, "plan": make_plan(to_plan, b.as_of, b.per_day, b.prep_days)}


@app.post("/api/check")
def check(b: Check):
    _day(b.as_of)
    call = _find(b)
    found, refused = _read(call, b.reading)
    got = judge(call, found, b.answers, b.as_of)
    facts = [{"field": f.field, "name": FIELDS[f.field], "line": f.line, "quote": f.quote, "by": f.by} for f in found]
    return {"result": got, "facts": facts, "refused": refused, "note": _note(call, got), "sent": masked_lines(call),
            "bad_reading": _bad_reading(call),
            "lines": [{"n": ln.n, "agent": ln.agent, "text": ln.text} for ln in call.lines]}


@app.post("/api/read")
def read(b: Which):
    call = _find(b)
    try:
        return {"source": "model", "reading": model.ask(call), "note": "A model pointed at the lines. Code checked each one."}
    except model.NoReading as e:
        return {"source": "rules", "reading": None, "note": str(e)}


@app.post("/api/score")
def score(b: Score):
    out, verdicts = {}, {}
    for policy in ("ask", "trust"):
        verdicts = {}
        for call in PAST.values():
            found, _ = _read(call, b.readings.get(call.id))
            verdicts[call.id] = judge(call, found, {}, call.called, policy)["verdict"]
        out[policy] = tally(LABELS, verdicts)
        if policy == "ask":
            out["verdicts"] = verdicts
    got = out["ask"]
    missed, unread = len(got["missed"]), got["calls"] - got["reviewed"]
    go = missed <= b.allowed_misses
    out["advice"] = {
        "go": go, "minutes": got["reviewed"] * b.minutes, "minutes_all": got["calls"] * b.minutes,
        "text": (f"On these {got['calls']} calls the check stays within your limit. {unread} turn-downs would close unread, and "
                 f"{missed} of them should not have. You allow {b.allowed_misses}. Repeat this on your own calls before it "
                 "closes any.") if go else
                (f"Do not let the check close calls on its own yet. {unread} of {got['calls']} turn-downs would close unread, "
                 f"and {missed} of them should not have. You allow {b.allowed_misses}. Use it to sort the pile, and keep a "
                 "person reading the rest.")}
    return out


@app.api_route("/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such_api(path: str):
    raise HTTPException(404, "No such address.")


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if _dist.is_dir():
    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(_dist / "index.html", headers={"cache-control": "no-cache"})

    app.mount("/", StaticFiles(directory=_dist), name="web")
