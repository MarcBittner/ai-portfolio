import copy
import json
import threading
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import audit, evals, llm
from .desk import Desk, Refused

app = FastAPI(title="Trade copilot order preview")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
_sessions: OrderedDict[str, Desk] = OrderedDict()
_lock = threading.Lock()


def desk_for(session: str) -> Desk:
    with _lock:
        d = _sessions.get(session)
        if d is None:
            d = _sessions[session] = Desk()
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(session)
        return d


Session = Header(default="anon", alias="x-session", max_length=64)
Role = Literal["trader", "viewer"]


class Ask(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    use_model: bool = True
    role: Role = "trader"


class Confirm(BaseModel):
    preview_id: str
    hash: str
    role: Role = "trader"


class Cancel(BaseModel):
    preview_id: str
    role: Role = "trader"


class Switch(BaseModel):
    feed_down: bool


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(session: str = Session):
    return desk_for(session).state()


@app.post("/api/ask")
def ask(body: Ask, session: str = Session):
    d = desk_for(session)

    def stream():
        trace = uuid.uuid4().hex[:12]
        try:
            for ev in d.ask(body.text, body.use_model, body.role, visitor=session):
                yield json.dumps({**ev, "trace": trace}) + "\n"
        except Refused as e:
            yield json.dumps({"type": "refused", "code": e.code, "message": str(e)}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


def guarded(fn):
    try:
        return fn()
    except Refused as e:
        raise HTTPException(409, {"code": e.code, "message": str(e)}) from e


@app.post("/api/confirm")
def confirm(body: Confirm, session: str = Session):
    return guarded(lambda: desk_for(session).confirm(body.preview_id, body.hash, body.role))


@app.post("/api/cancel")
def cancel(body: Cancel, session: str = Session):
    return guarded(lambda: desk_for(session).cancel(body.preview_id, body.role))


@app.post("/api/market/move")
def move(session: str = Session):
    d = desk_for(session)
    with d.lock:
        d.market.move()
    return d.state()


@app.post("/api/feed")
def feed(body: Switch, session: str = Session):
    d = desk_for(session)
    with d.lock:
        d.feed_down = body.feed_down
        d.quote_cache.clear()
    return d.state()


@app.get("/api/audit")
def log(session: str = Session):
    d = desk_for(session)
    with d.lock:
        return {"entries": d.log.entries, "replay": audit.replay(d.log.entries)}


@app.get("/api/audit/tamper")
def tamper(session: str = Session):
    """Replays a copy with one quantity edited. The real log is not touched."""
    d = desk_for(session)
    with d.lock:
        entries = copy.deepcopy(d.log.entries)
    for e in entries:
        if e["kind"] == "preview":
            e["data"]["preview"]["order"]["qty"] += 900
            return {"edited_entry": e["seq"], "replay": audit.replay(entries)}
    raise HTTPException(409, {"code": "empty", "message": "Preview an order first."})


@app.get("/api/eval")
def eval_(disable: str = ""):
    if disable and disable not in evals.GUARDS:
        raise HTTPException(422, "unknown guard")
    return {**evals.run(frozenset({disable} - {""})), "guards": evals.GUARDS}


@app.post("/api/reset")
def reset(session: str = Session):
    with _lock:
        _sessions.pop(session, None)
    return desk_for(session).state()
