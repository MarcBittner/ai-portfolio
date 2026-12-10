import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evals, llm, notes
from .desk import Desk, Refused

app = FastAPI(title="Fresh DC buy order desk")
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


class Decide(BaseModel):
    sku: str
    qty: int = Field(ge=0, le=5000)
    reason: str = ""
    accept_waste: bool = False


class Count(BaseModel):
    sku: str
    cases: int = Field(ge=0, le=5000)


class Note(BaseModel):
    text: str = Field(min_length=1, max_length=240)
    use_model: bool = True


class Apply(BaseModel):
    sku: str
    kind: Literal["demand_pct", "delay_days", "on_hand"]
    value: int
    note: str = Field(max_length=240)


def guarded(fn):
    try:
        return fn()
    except Refused as e:
        raise HTTPException(409, {"code": e.code, "message": str(e)}) from e


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(session: str = Session):
    return desk_for(session).state()


@app.post("/api/decide")
def decide(body: Decide, session: str = Session):
    return guarded(lambda: desk_for(session).decide(**body.model_dump()))


@app.post("/api/accept-clean")
def accept_clean(session: str = Session):
    return {"accepted": desk_for(session).accept_clean()}


@app.post("/api/count")
def count(body: Count, session: str = Session):
    return guarded(lambda: desk_for(session).confirm_count(body.sku, body.cases))


@app.post("/api/note")
def note(body: Note, session: str = Session):
    try:
        return notes.read(body.text, body.use_model, visitor=session)
    except notes.Rejected:
        raise HTTPException(409, {
            "code": "unclear",
            "message": "No change proposed. Name one product and a percent, "
                       "days late, or a counted number of cases.",
        }) from None


@app.post("/api/apply")
def apply(body: Apply, session: str = Session):
    return guarded(lambda: desk_for(session).apply(**body.model_dump()))


@app.get("/api/score")
def score(session: str = Session):
    return desk_for(session).score()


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
