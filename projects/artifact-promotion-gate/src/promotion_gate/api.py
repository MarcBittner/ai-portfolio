from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate, llm, releases, sign, vexdraft

app = FastAPI(title="artifact-promotion-gate")
_boards: OrderedDict[str, gate.Board] = OrderedDict()


def board(session: str) -> gate.Board:
    key = session[:64]
    if key not in _boards:
        _boards[key] = gate.Board()
        while len(_boards) > 200:
            _boards.popitem(last=False)
    _boards.move_to_end(key)
    return _boards[key]


class Target(BaseModel):
    release: str
    finding: str


class Draft(Target):
    note: str = Field(min_length=10, max_length=1200)


class Vex(Target):
    status: str
    justification: str = ""
    statement: str = Field(max_length=1200)
    role: str


class ExceptionRequest(Target):
    control: str = Field(max_length=1200)
    days: int
    requester: str


class Approval(Target):
    role: str


class Clock(BaseModel):
    days: int = Field(ge=0, le=365)


def _release(name: str) -> str:
    if name not in releases.RELEASES:
        raise HTTPException(404, "unknown release")
    return name


def _apply(action):
    try:
        action()
    except gate.Refused as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": llm.configured()}


@app.get("/api/releases")
def list_releases(x_session: str = Header("anon")):
    b = board(x_session)
    return {"releases": [{"name": n, "version": r["version"], "summary": r["summary"],
                          "decision": b.evaluate(n)["decision"]}
                         for n, r in releases.RELEASES.items()]}


@app.get("/api/releases/{name}")
def evaluate(name: str, x_session: str = Header("anon")):
    b = board(x_session)
    return {**b.evaluate(_release(name)), "log": b.log[-12:]}


@app.get("/api/releases/{name}/sbom")
def bill_of_materials(name: str):
    return gate.sbom(_release(name))


@app.get("/api/releases/{name}/record")
def record(name: str, x_session: str = Header("anon")):
    """The decision as a signed attestation, for an auditor or a deploy-time check."""
    result = board(x_session).evaluate(_release(name))
    predicate = {k: result[k] for k in ("decision", "reasons", "today", "checks")}
    predicate["findings"] = [
        {k: f[k] for k in ("id", "severity", "state", "why", "vex", "exception")}
        for f in result["findings"]]
    envelope = sign.attest(gate.KEY, name, result["digest"],
                           "https://example.com/promotion-decision/v1", predicate)
    return {"statement": sign.open_envelope(gate.KEY.public_key(), envelope), "envelope": envelope}


@app.post("/api/vex/draft")
def vex_draft(body: Draft, request: Request):
    advisory = releases.ADVISORIES.get(body.finding)
    if not advisory:
        raise HTTPException(404, "unknown finding")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return vexdraft.draft(body.note, advisory["title"], visitor=visitor)


@app.post("/api/vex")
def vex_accept(body: Vex, x_session: str = Header("anon")):
    _apply(lambda: board(x_session).accept_vex(
        body.release, body.finding, body.status, body.justification, body.statement, body.role))
    return {"ok": True}


@app.post("/api/exceptions")
def exception_request(body: ExceptionRequest, x_session: str = Header("anon")):
    _apply(lambda: board(x_session).request_exception(
        body.release, body.finding, body.control, body.days, body.requester))
    return {"ok": True}


@app.post("/api/exceptions/approve")
def exception_approve(body: Approval, x_session: str = Header("anon")):
    _apply(lambda: board(x_session).approve_exception(body.release, body.finding, body.role))
    return {"ok": True}


@app.post("/api/clock")
def clock(body: Clock, x_session: str = Header("anon")):
    board(x_session).days = body.days
    return {"today": board(x_session).today.isoformat()}


@app.post("/api/reset")
def reset(x_session: str = Header("anon")):
    _boards.pop(x_session[:64], None)
    return {"ok": True}


@app.get("/api/metrics")
def metrics(x_session: str = Header("anon")):
    return board(x_session).metrics()
