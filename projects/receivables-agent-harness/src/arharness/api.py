import re
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agent, evals, reader
from .world import CASES, CUSTOMERS, GUARDS, INVOICES, World, days_late

app = FastAPI(title="Receivables agent harness", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
_worlds: "OrderedDict[str, World]" = OrderedDict()
_lock = threading.Lock()
_model_calls: list[float] = []


def world(sid: str) -> World:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", sid):
        raise HTTPException(400, "x-session header must be 8 to 64 letters, digits or dashes")
    w = _worlds.pop(sid, None) or World()
    _worlds[sid] = w
    while len(_worlds) > 200:
        _worlds.popitem(last=False)
    return w


def view(w: World, run: dict | None = None) -> dict:
    return {
        "cases": [{"id": k, "title": v["title"], "email": v["email"], "customer": CUSTOMERS[v["customer"]]["name"]} for k, v in CASES.items()],
        "invoices": [
            {"id": i, "customer": CUSTOMERS[c]["name"], "amount": a, "open": w.open[i], "days_late": days_late(d)} for i, (c, a, d) in INVOICES.items()
        ],
        "journal": w.journal,
        "rules": vars(w.rules),
        "guards": [{"id": k, "label": v, "on": k not in w.off} for k, v in GUARDS.items()],
        "waiting": [{"id": r["id"], "case": r["case"], "pending": r["pending"]} for r in w.runs.values() if r["status"] == "waiting"],
        "run": {k: v for k, v in run.items() if k != "history"} if run else None,
    }


class RunIn(BaseModel):
    case: Literal["remittance", "overdue", "deduction", "paid-already", "write-off"]
    email: str | None = Field(None, max_length=600)
    lose_reply: bool = False


class DecideIn(BaseModel):
    run: str = Field(max_length=12)
    approve: bool
    note: str = Field("", max_length=200)


class RulesIn(BaseModel):
    credit_limit: int = Field(ge=0, le=10_000_000)
    payment_limit: int = Field(ge=0, le=100_000_000)
    remind_after_days: int = Field(ge=0, le=365)
    off: list[Literal["idempotency", "evidence", "approval"]] = []


class EvalIn(BaseModel):
    off: list[Literal["idempotency", "evidence", "approval"]] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"cache-control": "no-store"})


@app.get("/api/state")
def state(x_session: str = Header()):
    with _lock:
        return view(world(x_session))


@app.post("/api/run")
def run(body: RunIn, x_session: str = Header()):
    reading = None
    if body.email and body.email != CASES[body.case]["email"]:
        with _lock:
            world(x_session)
            now = time.monotonic()
            _model_calls[:] = [t for t in _model_calls if now - t < 60]
            use_model = len(_model_calls) < 10
            if use_model:
                _model_calls.append(now)
        # outside the lock: a slow model must not stall other visitors
        reading = reader.read(body.email, use_model)
    with _lock:
        w = world(x_session)
        if len(w.runs) >= 40:
            raise HTTPException(429, "Press Reset: this session holds 40 runs")
        w.lose_reply = body.lose_reply
        r = agent.start(w, body.case, body.email, reading)
        w.lose_reply = False if r["status"] != "waiting" else w.lose_reply
        return view(w, r)


@app.post("/api/decide")
def decide(body: DecideIn, x_session: str = Header()):
    with _lock:
        w = world(x_session)
        if body.run not in w.runs:
            raise HTTPException(404, "No such run: press Reset")
        try:
            return view(w, agent.decide(w, body.run, body.approve, body.note))
        except ValueError as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/rules")
def rules(body: RulesIn, x_session: str = Header()):
    with _lock:
        w = world(x_session)
        w.rules.credit_limit, w.rules.payment_limit, w.rules.remind_after_days = body.credit_limit, body.payment_limit, body.remind_after_days
        w.off = set(body.off)
        return view(w)


@app.post("/api/reset")
def reset(x_session: str = Header()):
    with _lock:
        world(x_session)
        _worlds[x_session] = World()
        return view(_worlds[x_session])


@app.post("/api/evals")
def run_evals(body: EvalIn, x_session: str = Header()):
    with _lock:
        world(x_session)
        return evals.run(set(body.off))


@app.exception_handler(Exception)
def crashed(_, __):
    return JSONResponse({"detail": "The run failed. Press Reset and try again."}, status_code=500)
