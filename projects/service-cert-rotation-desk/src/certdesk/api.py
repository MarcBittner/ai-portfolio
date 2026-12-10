from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from certdesk import diagnose, estate, evaluate, rotate, scan

app = FastAPI(title="Service certificate rotation desk")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 100


class Session:
    def __init__(self) -> None:
        self.estate = estate.build()
        self.log: list[str] = []
        self.lock = threading.Lock()


_sessions: OrderedDict[str, Session] = OrderedDict()
_sessions_lock = threading.Lock()


def session(x_session: str = Header("anon", max_length=64)) -> Session:
    with _sessions_lock:
        s = _sessions.get(x_session) or Session()
        _sessions[x_session] = s
        _sessions.move_to_end(x_session)
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
        return s


def known(s: Session, name: str) -> None:
    if name not in s.estate.services:
        raise HTTPException(404, "unknown service")


class Approval(BaseModel):
    approved_by: str = Field("", max_length=60)


class LogLine(BaseModel):
    line: str = Field(max_length=400)


def view(s: Session) -> dict:
    e = s.estate
    return {"services": scan.inventory(e), "plan": rotate.plan(e), "audit": s.log[-12:][::-1],
            "issuers": [{"name": a.name, "days_left": scan.days_left(a.cert), "revoked": len(a.revoked)} for a in (e.old, e.new)]}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(s: Session = Depends(session)) -> dict:
    with s.lock:
        return view(s)


@app.get("/api/diff/{name}")
def get_diff(name: str, s: Session = Depends(session)) -> dict:
    with s.lock:
        known(s, name)
        return {"diff": rotate.diff(s.estate, s.estate.services[name])}


@app.post("/api/trust")
def trust(s: Session = Depends(session)) -> dict:
    with s.lock:
        result = rotate.publish_trust(s.estate)
        s.log.append("trust bundle published with mesh-2026")
        return {**result, "state": view(s)}


@app.post("/api/rotate/{name}")
def post_rotate(name: str, body: Approval, s: Session = Depends(session)) -> dict:
    with s.lock:
        known(s, name)
        try:
            result = rotate.rotate(s.estate, name, body.approved_by)
        except rotate.Refused as e:
            raise HTTPException(409, str(e)) from e
        s.log.append(f"{name}: {'rotated' if result['applied'] else 'rotation stopped at canary'}, approved by {body.approved_by.strip()}")
        return {**result, "state": view(s)}


@app.get("/api/logs")
def logs() -> dict:
    return diagnose.LOGS


@app.post("/api/diagnose")
def post_diagnose(body: LogLine, request: Request, s: Session = Depends(session)) -> dict:
    who = request.headers.get("x-forwarded-for", request.client.host if request.client else "")[:64]
    return diagnose.diagnose(s.estate, body.line, who)


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()
