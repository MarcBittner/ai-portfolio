import os
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .engine import Session, ShipError

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 300
MAX_NOTES = 15

app = FastAPI(title="self-serve-progressive-delivery", docs_url=None, redoc_url=None)
sessions: OrderedDict[str, Session] = OrderedDict()


class Act(BaseModel):
    session: str = Field(min_length=1, max_length=64)
    change: str = Field(max_length=16)
    approver: str = Field(default="", max_length=60)


def _session(sid: str) -> Session:
    if sid not in sessions:
        sessions[sid] = Session()
        while len(sessions) > MAX_SESSIONS:
            sessions.popitem(last=False)
    sessions.move_to_end(sid)
    return sessions[sid]


@app.exception_handler(ShipError)
async def _ship_error(_: Request, exc: ShipError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(session: str):
    return _session(session[:64]).snapshot()


@app.get("/api/change")
def change(session: str, change: str):
    return _session(session[:64]).view(change)


def _after(s: Session, cid: str) -> dict:
    return {"change": s.view(cid), **s.snapshot()}


@app.post("/api/fix")
def fix(body: Act):
    s = _session(body.session)
    s.fix(body.change)
    return _after(s, body.change)


@app.post("/api/approve")
def approve(body: Act):
    s = _session(body.session)
    s.approve(body.change, body.approver)
    return _after(s, body.change)


@app.post("/api/ship")
def ship(body: Act):
    s = _session(body.session)
    s.ship(body.change)
    return _after(s, body.change)


@app.post("/api/explain")
def explain(body: Act, request: Request):
    s = _session(body.session)
    view = s.view(body.change)
    if not view["rollout"] or not view["rollout"]["logs"]:
        raise ShipError("there is no stopped rollout to explain")
    if s.notes >= MAX_NOTES:
        raise ShipError("explanation limit reached for this session", 429)
    s.notes += 1
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return llm.explain(view, visitor.split(",")[0].strip())
