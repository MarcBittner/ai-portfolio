from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, engagement
from . import systems as S
from .audit import Audit

app = FastAPI(title="health-system-agent-integration-desk")
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 200


class Case(BaseModel):
    session: str = Field(max_length=64)
    patient: str = Field(max_length=12)


class Approval(BaseModel):
    session: str = Field(max_length=64)
    patient: str = Field(max_length=12)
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


def pid_or_404(pid: str) -> str:
    if pid not in S.EHR:
        raise HTTPException(404, "unknown patient")
    return pid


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
        "queue": [
            {"id": p, "label": agent.mask(p), "drug": S.EHR[p]["order"]["drug"], "ship_due": S.PHARMACY[p]["ship_due"], "fill": S.PHARMACY[p]["fill"]}
            for p in S.EHR
        ],
        "phases": [{"name": n, "work": w, "deliverable": d} for n, w, d in engagement.PHASES],
        "checks": [{"id": i, "text": t, "owner": o, "blocking": i in engagement.BLOCKING} for i, t, o in engagement.CHECKS],
    }


@app.post("/api/investigate")
def investigate(c: Case):
    pid = pid_or_404(c.patient)
    s = session(c.session)
    res = agent.investigate(pid)
    s["cases"][pid] = res
    s["approved"].pop(pid, None)
    s["audit"].add("investigate", f"{res['patient']} {res['cause']}")
    return res


@app.post("/api/approve")
def approve(a: Approval):
    pid = pid_or_404(a.patient)
    s = session(a.session)
    case = s["cases"].get(pid)
    if not case or not case["proposal"]:
        raise HTTPException(409, "investigate the case first; this one has no proposed action")
    prop = case["proposal"]
    if a.role != prop["approver"] or not a.name.strip():
        raise HTTPException(422, f"a name and the role '{prop['approver']}' are required")
    s["approved"][pid] = {"role": a.role, "name": a.name.strip(), "tool": prop["tool"]}
    s["audit"].add("write", f"{prop['tool']} for {case['patient']} approved by {a.role}")
    return {"ok": True, "executed": prop["tool"], "audit_valid": s["audit"].valid()}


@app.get("/api/audit")
def audit(session_id: str):
    s = session(session_id)
    return {"rows": s["audit"].rows, "valid": s["audit"].valid()}


@app.get("/api/readout")
def readout(session_id: str):
    s = session(session_id)
    cases = list(s["cases"].values())
    stuck = [c for c in cases if c["cause"] != "on track"]
    causes: dict[str, int] = {}
    for c in stuck:
        causes[c["cause"]] = causes.get(c["cause"], 0) + 1
    minutes = sum(engagement.MINUTES.get(c["cause"], 0) for c in stuck)
    return {
        "investigated": len(cases),
        "stuck": len(stuck),
        "actions_approved": len(s["approved"]),
        "causes": causes,
        "minutes_saved_estimate": minutes,
        "headline": (
            f"{len(stuck)} of {len(cases)} investigated refills were stuck; {len(s['approved'])} fixes approved by a named person."
            if cases
            else "Investigate cases in the queue to build the readout."
        ),
        "backlog": [{"cause": k, "count": v, "component": engagement.COMPONENTS.get(k, "Escalate to a person")} for k, v in sorted(causes.items(), key=lambda x: -x[1])],
    }


@app.post("/api/golive")
def golive(c: Checks):
    return engagement.readiness(c.done)
