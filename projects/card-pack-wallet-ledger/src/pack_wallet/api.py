from __future__ import annotations

import re
import tempfile
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import attacks, llm, recon
from .ledger import PACKS, Ledger, Refused

app = FastAPI(title="Card pack wallet ledger", version="0.1.0")
STATIC = Path(__file__).parent / "static"
DATA = Path(tempfile.mkdtemp(prefix="pack-wallet-"))
MAX_SESSIONS = 100
MAX_TXNS = 1500
_sessions: OrderedDict[str, tuple[Ledger, list]] = OrderedDict()
_lock = threading.Lock()


def world(session: str) -> tuple[Ledger, list]:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", session):
        raise HTTPException(400, "bad session id")
    with _lock:
        if session not in _sessions:
            book = Ledger(str(DATA / f"{session}-{uuid.uuid4().hex[:6]}.db"))
            _sessions[session] = (book, recon.seed(book))
            while len(_sessions) > MAX_SESSIONS:
                _, (old, _report) = _sessions.popitem(last=False)
                Path(old.path).unlink(missing_ok=True)
        _sessions.move_to_end(session)
        return _sessions[session]


class Action(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{6,64}$")
    pack: str = "starter"
    card_id: int = 0
    cents: int = Field(default=0, ge=0, le=100_000)


class BreakRef(BaseModel):
    break_id: str = Field(max_length=80)


def state(book: Ledger, report: list) -> dict:
    return {
        **book.snapshot(attacks.USER),
        "breaks": recon.find_breaks(book, report),
        "packs": [{"id": k, "name": n, "cents": c} for k, (n, c) in PACKS.items()],
    }


def guard(book: Ledger) -> None:
    if book.snapshot(attacks.USER)["transactions"] > MAX_TXNS:
        raise HTTPException(429, "this demo ledger is full; press Reset")


@app.get("/health")
def health():
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state(x_session: str = Header()):
    return state(*world(x_session))


@app.post("/api/reset")
def reset(x_session: str = Header()):
    with _lock:
        old = _sessions.pop(x_session, None)
    if old:
        Path(old[0].path).unlink(missing_ok=True)
    return state(*world(x_session))


@app.post("/api/do/{op}")
def do(op: str, a: Action, x_session: str = Header()):
    book, report = world(x_session)
    guard(book)
    user = attacks.USER
    ops = {
        "deposit": lambda: book.deposit(a.key, user, a.cents),
        "buy": lambda: book.buy_pack(a.key, user, a.pack),
        "sell": lambda: book.sell_back(a.key, user, a.card_id),
        "ship": lambda: book.ship(a.key, user, a.card_id),
        "withdraw": lambda: book.withdraw(a.key, user, a.cents),
    }
    if op not in ops:
        raise HTTPException(404, "unknown operation")
    try:
        result = ops[op]()
    except Refused as e:
        raise HTTPException(409, str(e)) from e
    return {"result": result, "state": state(book, report)}


@app.post("/api/attack/{name}")
def attack(name: str, x_session: str = Header()):
    book, report = world(x_session)
    guard(book)
    if name not in attacks.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return {"result": attacks.SCENARIOS[name](book), "state": state(book, report)}


@app.post("/api/recon/propose")
def propose(ref: BreakRef, x_session: str = Header()):
    book, report = world(x_session)
    brk = next((b for b in recon.find_breaks(book, report) if b["id"] == ref.break_id), None)
    if brk is None:
        raise HTTPException(404, "break not open")
    return recon.propose(book, brk, visitor=x_session)


@app.post("/api/recon/approve")
def approve(ref: BreakRef, x_session: str = Header()):
    book, report = world(x_session)
    try:
        result = recon.approve(book, report, ref.break_id)
    except Refused as e:
        raise HTTPException(409, str(e)) from e
    return {"result": result, "state": state(book, report)}
