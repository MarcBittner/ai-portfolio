from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import ops

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 500

app = FastAPI(title="Sandbox refresh desk")
_sessions: OrderedDict[str, dict] = OrderedDict()
_lock = Lock()


def _state(sid: str) -> dict:
    sid = sid[:64] or "shared"
    state = _sessions.setdefault(sid, ops.new_state())
    _sessions.move_to_end(sid)
    while len(_sessions) > MAX_SESSIONS:
        _sessions.popitem(last=False)
    return state


def _run(sid: str, action):
    with _lock:
        state = _state(sid)
        try:
            action(state)
        except ops.Refused as e:
            raise HTTPException(409, str(e)) from e
        return ops.view(state)


class Refresh(BaseModel):
    sandbox: str
    discard: bool = False


class Fix(BaseModel):
    sandbox: str
    user: str
    code: str


class Component(BaseModel):
    env: str
    key: str


class Release(BaseModel):
    target: str
    approver: str = ""


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state_view(x_session: str = Header("")):
    return _run(x_session, lambda s: None)


@app.post("/api/reset")
def reset(x_session: str = Header("")):
    with _lock:
        _sessions.pop(x_session[:64] or "shared", None)
    return _run(x_session, lambda s: None)


@app.post("/api/refresh")
def refresh(body: Refresh, x_session: str = Header("")):
    return _run(x_session, lambda s: ops.refresh(s, body.sandbox, discard=body.discard))


@app.post("/api/fix")
def fix(body: Fix, x_session: str = Header("")):
    return _run(x_session, lambda s: ops.fix_user(s, body.sandbox, body.user, body.code))


@app.post("/api/capture")
def capture(body: Component, x_session: str = Header("")):
    return _run(x_session, lambda s: ops.capture(s, body.env, body.key))


@app.post("/api/revert")
def revert(body: Component, x_session: str = Header("")):
    return _run(x_session, lambda s: ops.revert(s, body.env, body.key))


@app.post("/api/gate")
def gate(body: Release, x_session: str = Header("")):
    with _lock:
        try:
            return {"checks": ops.gate(_state(x_session), body.target, body.approver)}
        except ops.Refused as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/release")
def release(body: Release, x_session: str = Header("")):
    return _run(x_session, lambda s: ops.release(s, body.target, body.approver))


@app.get("/api/audit.csv", response_class=PlainTextResponse)
def audit_csv(session: str = ""):
    with _lock:
        return PlainTextResponse(ops.audit_csv(_state(session)), media_type="text/csv",
                                 headers={"Content-Disposition": 'attachment; filename="evidence.csv"'})


@app.get("/api/pipeline", response_class=PlainTextResponse)
def pipeline():
    return (STATIC / "release.yml").read_text()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
