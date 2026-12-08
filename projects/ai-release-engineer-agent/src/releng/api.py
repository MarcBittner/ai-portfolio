"""FastAPI service. State is per browser session, in memory, and resets on restart."""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from releng import __version__, evalrun, llm, note
from releng.data import (
    ENV_DIR,
    MAX_CHANGED,
    MAX_DISTURBED_PCT,
    MAX_MAJOR_BUMPS,
    read_docs,
)
from releng.detect import advisories_for, detect
from releng.planner import Session

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
_sessions: OrderedDict[str, Session] = OrderedDict()
_docs = read_docs(ENV_DIR)

app = FastAPI(title="ai-release-engineer-agent", version=__version__)


def session(sid: str | None) -> Session:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = Session()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def snapshot(s: Session) -> dict:
    found = detect(s.env)
    ids = [f["id"] for f in found]
    vuln = [f for f in found if f["id"].startswith("vuln")]
    pkgs = []
    for p in s.env.pkgs.values():
        pkgs.append(p.to_dict() | {
            "advisories": [a["id"] for a in advisories_for(s.env, p.name)],
            "dependents": sorted(s.env.dependents(p.name)),
            "findings": [f["id"] for f in found if f["pkg"] == p.name]})
    return {
        "packages": pkgs,
        "summary": {"closure": len(pkgs), "vulnerable": len(vuln),
                    "worst_cvss": max((a["cvss"] for a in s.env.advisories
                                       if a["id"] in {f["advisory"] for f in vuln}),
                                      default=0),
                    "unpinned": ids.count("unpinned"),
                    "mismatch": ids.count("hash-mismatch"),
                    "unattested": ids.count("no-provenance"), "findings": len(found)},
        "findings": found,
        "changes": [c.to_dict() for c in s.changes.values()],
        "audit": s.audit,
        "limits": {"changed": MAX_CHANGED, "pct": MAX_DISTURBED_PCT,
                   "majors": MAX_MAJOR_BUMPS},
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "llm_gateway": llm.configured()}


@app.get("/api/state")
def state(x_session: str | None = Header(None)) -> dict:
    return snapshot(session(x_session))


@app.get("/api/inputs")
def inputs() -> dict:
    return {n: json.dumps(_docs[n], indent=1) for n in ("manifest", "sbom", "lock")}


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
    packages: list[str]


@app.post("/api/propose")
def propose(p: Proposal, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    try:
        s.propose(p.packages)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return snapshot(s)


@app.post("/api/reset")
def reset(x_session: str | None = Header(None)) -> dict:
    _sessions.pop((x_session or "anon")[:64], None)
    return snapshot(session(x_session))


@app.post("/api/note")
def release_note(request: Request, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return note.draft(s.env, visitor.split(",")[0].strip())


@app.get("/api/eval")
def eval_report() -> dict:
    r = evalrun.run()
    return {"result": r, "problems": evalrun.check(r), "floors": evalrun.FLOORS,
            "markdown": evalrun.markdown(r)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
