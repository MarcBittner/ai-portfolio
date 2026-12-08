"""FastAPI service. State is per browser session, in memory, and resets on restart."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from buildout import __version__, brief, evalrun, feed, llm
from buildout.data import (
    MAX_BLAST_CAPEX_PCT,
    MAX_BLAST_CORES_PCT,
    MAX_BLAST_RACKS,
    MAX_OVERSUB,
    TODAY,
    to_dict,
)
from buildout.model import critical_po, oversub, power, site_ready, slack_days
from buildout.planner import Session

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
_sessions: OrderedDict[str, Session] = OrderedDict()

app = FastAPI(title="datacenter-buildout-tracker", version=__version__)


def session(sid: str | None) -> Session:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = Session()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def snapshot(s: Session) -> dict:
    st = s.state
    sites = []
    for site in st.sites:
        racks = [{**to_dict(r), "cores": r.cores, "oversub": oversub(r)}
                 for r in st.racks if r.site == site.id]
        sites.append({**to_dict(site), "ready": site_ready(site, st.pos).isoformat(),
                      "slack_days": slack_days(site, st.pos), "power": power(site, st.racks),
                      "critical_po": critical_po(site, st.pos).id, "racks": racks,
                      "pos": [{**to_dict(p), "arrival": p.arrival.isoformat(),
                               "delivered": p.delivered}
                              for p in st.pos if p.site == site.id]})
    return {"today": TODAY.isoformat(), "sites": sites, "findings": st.findings(),
            "changes": [c.to_dict() for c in s.changes.values()], "audit": s.audit,
            "burnin": [to_dict(b) for b in st.burnin],
            "limits": {"racks": MAX_BLAST_RACKS, "cores_pct": MAX_BLAST_CORES_PCT,
                       "capex_pct": MAX_BLAST_CAPEX_PCT, "oversub": MAX_OVERSUB}}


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
    pos: list[str]


@app.post("/api/propose")
def propose(p: Proposal, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    try:
        s.propose(p.pos)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return snapshot(s)


@app.post("/api/reset")
def reset(x_session: str | None = Header(None)) -> dict:
    _sessions.pop((x_session or "anon")[:64], None)
    return snapshot(session(x_session))


def _visitor(request: Request) -> str:
    v = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return v.split(",")[0].strip()


@app.post("/api/feed")
def read_feed(request: Request, x_session: str | None = Header(None)) -> dict:
    return feed.read(session(x_session).state.pos, _visitor(request))


@app.post("/api/brief")
def status_brief(request: Request, x_session: str | None = Header(None)) -> dict:
    return brief.draft(session(x_session).state, _visitor(request))


@app.get("/api/eval")
def eval_report() -> dict:
    r = evalrun.run()
    return {"result": r, "problems": evalrun.check(r), "floors": evalrun.FLOORS,
            "markdown": evalrun.markdown(r)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
