import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from stalled import compare, funnel, reader, replies
from stalled import requests as letters
from stalled.data import ORDERS, TODAY

STATIC = Path(__file__).parent / "static"
STUCK = [o for o in ORDERS if o.note]
LABELS = reader.labels()
READINGS: dict = {}  # who read the notes -> {order number: reason}
MAX_BODY = 20_000


def read_notes(recorded_only: bool = False) -> None:
    notes = [o.note for o in STUCK]
    if recorded_only:
        saved = reader.recorded()
        got, who = {n: saved[n] for n in notes}, "recorded"
    else:
        got, who = reader.readings(notes)
    READINGS[who] = {o.number: got[o.note] for o in STUCK}
    READINGS["current"] = who


@asynccontextmanager
async def lifespan(app: FastAPI):
    # The recorded answers serve at once; a live model, if set, takes over when it has read everything.
    read_notes(recorded_only=True)
    if reader.gateway_set():
        threading.Thread(target=read_notes, daemon=True).start()
    yield


app = FastAPI(title="Stalled order money finder", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST" and len(await request.body()) > MAX_BODY:
        return JSONResponse({"detail": "That request is too long."}, status_code=413)
    return await call_next(request)


def saveable(read: dict) -> list:
    """Orders at the costliest step whose missing item the doctor's office can supply."""
    top = max(funnel.steps(ORDERS), key=lambda s: s["money"])["step"]
    found = [o for o in STUCK if o.stopped_at == top and read[o.number] in reader.DOCTOR_REASONS]
    return sorted(found, key=lambda o: (-funnel.stake(o), o.number))


def measure(read: dict) -> dict:
    by_note = {o.note: read[o.number] for o in STUCK}
    pairs = [(row["label"], by_note[row["note"]], row) for row in LABELS]
    misses = [{"note": r["note"], "label": reader.REASONS[want], "model": reader.REASONS[got]}
              for want, got, r in pairs if want != got]
    return {
        "of": len(pairs),
        "right": sum(want == got for want, got, _ in pairs),
        "wrong": sum(want != got and got != "unclear" for want, got, _ in pairs),
        "not_clear": sum(want != got and got == "unclear" for want, got, _ in pairs),
        "said_unclear_rightly": sum(want == got == "unclear" for want, got, _ in pairs),
        "word_rule_right": sum(reader.keyword_read(r["note"]) == want for want, _, r in pairs),
        "misses": misses,
    }


@app.get("/health")
def health():
    return {"ok": True, "orders": len(ORDERS)}


@app.get("/api/board")
def board():
    who = READINGS["current"]
    read = READINGS[who]
    steps = funnel.steps(ORDERS)
    money = max(steps, key=lambda s: s["money"])
    at_top = [o for o in STUCK if o.stopped_at == money["step"]]
    counts = {code: sum(read[o.number] == code for o in at_top) for code in reader.REASONS}
    reasons = [{"code": c, "text": reader.REASONS[c], "count": n, "doctor": c in reader.DOCTOR_REASONS}
               for c, n in sorted(counts.items(), key=lambda kv: -kv[1]) if n]
    rows = compare.channels(ORDERS)
    worst = min(rows, key=lambda r: r["raw"])["channel"]
    return {
        "orders": len(ORDERS),
        "steps": steps,
        "most_money": money,
        "most_people": max(steps, key=lambda s: s["people"]),
        "reasons": reasons,
        "reason": next(r for r in reasons if r["code"] != "unclear"),
        "channels": rows,
        "suspect": {"channel": worst, "gap_raw": compare.gap(rows, worst, "raw"),
                    "gap_same_mix": compare.gap(rows, worst, "same_mix")},
        "saveable": [{"order": o.number, "value": o.value, "stake": funnel.stake(o), "channel": o.channel,
                      "insurer": o.insurer, "waiting_days": (TODAY - max(d for d in o.dates if d)).days,
                      "missing": reader.REASONS[read[o.number]], "note": o.note} for o in saveable(read)],
        "reader": who,
        "measure": measure(read),
    }


Who = Literal["recorded", "live", "rules"]


class Prepare(BaseModel):
    reader: Who = "recorded"


class Run(BaseModel):
    reader: Who = "recorded"
    approved: list[Annotated[str, StringConstraints(max_length=12)]] = Field(max_length=600)
    seed: int | None = Field(default=None, ge=0, lt=2**31)


def readings_of(who: str) -> dict:
    if who not in READINGS:
        raise HTTPException(409, "Those readings are gone. Press Reset sample data.")
    return READINGS[who]


@app.post("/api/requests")
def prepare(body: Prepare | None = None):
    read = readings_of(body.reader if body else "recorded")
    out = []
    for o in saveable(read):
        code, rule = read[o.number], reader.keyword_read(o.note)
        out.append({"order": o.number, "reason": code, "missing": reader.REASONS[code], "note": o.note,
                    "stake": funnel.stake(o), "text": letters.text(o.number, code),
                    "check": reader.REASONS[rule] if rule not in ("unclear", code) else ""})
    return {"requests": out}


@app.post("/api/run")
def run(body: Run):
    read = readings_of(body.reader)
    orders = saveable(read)
    approved = set(body.approved)
    if not approved:
        raise HTTPException(422, "Approve at least one request first.")
    if approved - {o.number for o in orders}:
        raise HTTPException(422, "That list has an order that cannot be asked about.")
    seed = body.seed if body.seed is not None else secrets.randbelow(2**31)
    result = replies.run(orders, approved, read, seed)
    top = max(funnel.steps(ORDERS), key=lambda s: s["money"])
    back = result["weeks"][-1]
    result.update(
        approved=len(approved),
        struck=len(orders) - len(approved),
        money_before=top["money"],
        money_after=top["money"] - back["money_back"],
        people_before=top["people"],
        people_after=top["people"] - back["completed"],
    )
    return result


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
