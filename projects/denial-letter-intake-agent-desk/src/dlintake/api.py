from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, engagement, ingest
from . import systems as S
from .audit import Audit

app = FastAPI(title="denial-letter-intake-agent-desk")
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 200
HANDLED_MINUTES = 3


class Case(BaseModel):
    session: str = Field(max_length=64)
    doc: str = Field(max_length=8)


class Approval(Case):
    role: str = Field(max_length=40)
    name: str = Field(max_length=60)


class Checks(BaseModel):
    done: list[str]


def session(sid: str) -> dict:
    if sid not in SESSIONS:
        SESSIONS[sid] = {"cases": {}, "approved": {}, "audit": Audit()}
        if len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


def doc_or_404(doc: str) -> str:
    if doc not in ingest.DOCS:
        raise HTTPException(404, "unknown document")
    return doc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/overview")
def overview():
    return {
        "today": S.TODAY,
        "systems": S.SYSTEMS,
        "inbox": [{"id": d, "kind": k, "preview": agent.redact(t).splitlines()[0]} for d, (k, t) in ingest.DOCS.items()],
        "phases": [{"name": n, "work": w, "deliverable": d} for n, w, d in engagement.PHASES],
        "checks": [{"id": i, "text": t, "owner": o, "blocking": i in engagement.BLOCKING} for i, t, o in engagement.CHECKS],
    }


@app.post("/api/investigate")
def investigate(c: Case):
    d = doc_or_404(c.doc)
    s = session(c.session)
    res = agent.investigate(d)
    s["cases"][d] = res
    s["approved"].pop(d, None)
    s["audit"].add("investigate", f"{d} {res['cause']}")
    return {k: v for k, v in res.items() if k != "pid"}


@app.post("/api/approve")
def approve(a: Approval):
    d = doc_or_404(a.doc)
    s = session(a.session)
    case = s["cases"].get(d)
    if not case or not case["proposal"]:
        raise HTTPException(409, "investigate the document first; this one has no proposed action")
    prop = case["proposal"]
    if a.role != prop["approver"] or not a.name.strip():
        raise HTTPException(422, f"a name and the role '{prop['approver']}' are required")
    s["approved"][d] = {"role": a.role, "name": a.name.strip(), "tool": prop["tool"]}
    s["audit"].add("write", f"{prop['tool']} for {case['patient']} approved by {a.role}")
    return {"ok": True, "executed": prop["tool"], "audit_valid": s["audit"].valid()}


@app.get("/api/audit")
def audit(session_id: str):
    s = session(session_id)
    return {"rows": s["audit"].rows, "valid": s["audit"].valid()}


@app.get("/api/readout")
def readout(session_id: str, monthly: int = 400):
    s = session(session_id)
    monthly = max(0, min(monthly, 100000))
    cases = list(s["cases"].values())
    open_ = [c for c in cases if c["cause"] != "already resolved"]
    causes: dict[str, int] = {}
    for c in open_:
        causes[c["cause"]] = causes.get(c["cause"], 0) + 1
    per_doc = [engagement.MINUTES.get(c["cause"], 0) for c in cases]
    avg_manual = sum(per_doc) / len(per_doc) if per_doc else 0
    unreadable = sum(c["cause"] == "unreadable document" for c in cases)
    handled_share = (len(cases) - unreadable) / len(cases) if cases else 0
    saved_hours = round(monthly * handled_share * max(avg_manual - HANDLED_MINUTES, 0) / 60)
    return {
        "investigated": len(cases),
        "stuck": len(open_),
        "unreadable": unreadable,
        "actions_approved": len(s["approved"]),
        "causes": causes,
        "minutes_saved_estimate": sum(per_doc),
        "monthly": monthly,
        "monthly_hours_saved_estimate": saved_hours,
        "headline": (
            f"{len(cases)} documents read: {len(open_)} still need a fix, {len(cases) - len(open_)} were already resolved, "
            f"{unreadable} went to a person; {len(s['approved'])} fixes approved by a named person."
            if cases
            else "Investigate documents in the inbox to build the readout."
        ),
        "backlog": [{"cause": k, "count": v, "component": engagement.COMPONENTS.get(k, "Escalate to a person")} for k, v in sorted(causes.items(), key=lambda x: -x[1])],
    }


@app.post("/api/golive")
def golive(c: Checks):
    return engagement.readiness(c.done)
