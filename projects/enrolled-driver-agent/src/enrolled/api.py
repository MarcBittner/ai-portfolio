import hashlib
import secrets
from collections import OrderedDict
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evals, planner
from .agent import CHANNELS, VERSIONS, Session, state, turn
from .data import BORROWERS, PASSAGES

MAX_SESSIONS = 300
MAX_TURNS = 40
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Enrolled driver agent", docs_url="/docs", redoc_url=None)
_sessions: OrderedDict[str, Session] = OrderedDict()
_lock = Lock()


class Start(BaseModel):
    borrower: str
    channel: Literal["web", "sms", "email", "phone"] = "web"
    version: Literal["current", "save_offer", "trust_phone"] = "current"


class Message(BaseModel):
    session: str
    text: str = Field(min_length=1, max_length=400)
    use_model: bool = False


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/setup")
def setup() -> dict:
    return {"borrowers": [{k: b[k] for k in ("id", "first", "last", "zip", "loan_last4", "lender", "state", "car")} for b in BORROWERS.values()],
            "channels": CHANNELS, "versions": VERSIONS, "model_available": bool(planner.GATEWAY),
            "help": [{"id": i, "title": t, "text": x} for i, t, x in PASSAGES]}


@app.post("/api/session")
def start(body: Start) -> dict:
    if body.borrower not in BORROWERS:
        raise HTTPException(404, "unknown borrower")
    sid = secrets.token_urlsafe(16)
    with _lock:
        _sessions[sid] = Session(borrower_id=body.borrower, channel=body.channel, version=body.version)
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    return {"session": sid, "state": state(_sessions[sid])}


@app.post("/api/message")
def message(body: Message, request: Request) -> dict:
    with _lock:
        s = _sessions.get(body.session)
    if s is None:
        raise HTTPException(404, "conversation expired; start a new one")
    if len(s.log) >= MAX_TURNS:
        raise HTTPException(409, "this conversation is at its limit; start a new one")
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    result = turn(s, body.text.strip(), body.use_model, hashlib.sha256(ip.encode()).hexdigest()[:16])
    return {"turn": result, "state": state(s)}


@app.get("/api/evals")
def evaluate() -> dict:
    return {"runs": [evals.run(v) for v in VERSIONS]}
