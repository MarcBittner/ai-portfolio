"""FastAPI service. State is per browser session, in memory, and resets on restart."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from clusterplan import __version__, adr, evalrun, llm
from clusterplan.data import (
    API_QPS_CAPACITY,
    MAX_BLAST_GPU_PCT,
    MAX_BLAST_PODS_PCT,
    MAX_BLAST_TENANTS,
)
from clusterplan.detect import detect
from clusterplan.model import host_load, options, recommend
from clusterplan.planner import Session

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
_sessions: OrderedDict[str, Session] = OrderedDict()

app = FastAPI(title="multitenant-cluster-planner", version=__version__)


def session(sid: str | None) -> Session:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = Session()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def snapshot(s: Session) -> dict:
    shared = sum(1 for t in s.tenants if t.model == "shared")
    return {
        "tenants": [{**t.to_dict(), "recommended": recommend(t),
                     "options": options(t, shared)} for t in s.tenants],
        "load": host_load(s.tenants),
        "findings": detect(s.tenants),
        "changes": [c.to_dict() for c in s.changes.values()],
        "audit": s.audit,
        "limits": {"tenants": MAX_BLAST_TENANTS, "pods_pct": MAX_BLAST_PODS_PCT,
                   "gpu_pct": MAX_BLAST_GPU_PCT, "qps_capacity": API_QPS_CAPACITY},
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "llm_gateway": llm.configured()}


@app.get("/api/state")
def state(x_session: str | None = Header(None)) -> dict:
    return snapshot(session(x_session))


@app.post("/api/analyze")
def analyze(x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    s.analyze()
    return snapshot(s)


def _act(x_session: str | None, fn_name: str, cid: str) -> dict:
    s = session(x_session)
    if cid not in s.changes:
        raise HTTPException(404, f"no change {cid}; press Analyze first")
    try:
        getattr(s, fn_name)(cid)
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e
    return snapshot(s)


@app.post("/api/changes/{cid}/approve")
def approve(cid: str, x_session: str | None = Header(None)) -> dict:
    return _act(x_session, "approve", cid)


@app.post("/api/changes/{cid}/apply")
def apply(cid: str, x_session: str | None = Header(None)) -> dict:
    return _act(x_session, "apply", cid)


class Proposal(BaseModel):
    tenants: list[str]
    target: str


@app.post("/api/propose")
def propose(p: Proposal, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    try:
        s.propose(p.tenants, p.target)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return snapshot(s)


@app.post("/api/reset")
def reset(x_session: str | None = Header(None)) -> dict:
    _sessions.pop((x_session or "anon")[:64], None)
    return snapshot(session(x_session))


@app.post("/api/adr")
def adr_draft(request: Request, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return adr.draft(s.tenants, visitor.split(",")[0].strip())


@app.get("/api/eval")
def eval_report() -> dict:
    r = evalrun.run()
    return {"result": r, "problems": evalrun.check(r), "floors": evalrun.FLOORS,
            "markdown": evalrun.markdown(r)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
