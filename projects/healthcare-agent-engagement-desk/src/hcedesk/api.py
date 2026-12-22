from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, design, engagement, session_brief
from . import systems as S
from .audit import Audit

app = FastAPI(title="healthcare-agent-engagement-desk")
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


class SessionOnly(BaseModel):
    session: str = Field(max_length=64)


class Decision(BaseModel):
    session: str = Field(max_length=64)
    decision: str = Field(max_length=40)
    option: str = Field(max_length=40)


class Checks(BaseModel):
    session: str = Field(max_length=64)
    done: list[str]


class BriefRequest(BaseModel):
    session: str = Field(max_length=64)
    audience: str = Field(max_length=40)


def session(sid: str) -> dict:
    if sid not in SESSIONS:
        SESSIONS[sid] = {
            "cases": {},
            "approved": {},
            "audit": Audit(),
            "inventory_confirmed": False,
            "decisions": {},
            "integration": None,
            "golive_done": [],
            "briefs": set(),
        }
        if len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


def pid_or_404(pid: str) -> str:
    if pid not in S.EHR:
        raise HTTPException(404, "unknown patient")
    return pid


def snapshot(sid: str) -> dict:
    s = session(sid)
    cases = list(s["cases"].values())
    stuck_cases = [c for c in cases if c["cause"] != "on track"]
    causes: dict[str, int] = {}
    for c in stuck_cases:
        causes[c["cause"]] = causes.get(c["cause"], 0) + 1
    minutes = sum(engagement.MINUTES.get(c["cause"], 0) for c in stuck_cases)
    backlog = [
        {"cause": k, "count": v, "component": engagement.COMPONENTS.get(k, "Escalate to a person")}
        for k, v in sorted(causes.items(), key=lambda x: -x[1])
    ]
    design_review = design.evaluate_design(s["decisions"])
    readiness = engagement.readiness(s["golive_done"])
    prog = engagement.progress(
        {
            "investigated": len(cases),
            "approved": len(s["approved"]),
            "inventory_confirmed": s["inventory_confirmed"],
            "design": design_review,
            "integration": s["integration"],
            "golive": readiness,
            "briefs_generated": len(s["briefs"]),
            "cases_total": len(S.EHR),
        }
    )
    return {
        "client": S.CLIENT,
        "today": S.TODAY,
        "cases_total": len(S.EHR),
        "investigated": len(cases),
        "stuck": len(stuck_cases),
        "approved": len(s["approved"]),
        "causes": causes,
        "minutes_saved": minutes,
        "backlog": backlog,
        "design": design_review,
        "readiness": readiness,
        "integration": s["integration"],
        "inventory_confirmed": s["inventory_confirmed"],
        "audit_rows": len(s["audit"].rows),
        "audit_valid": s["audit"].valid(),
        "briefs": len(s["briefs"]),
        "phases": prog["phases"],
        "next_gate": prog["next_gate"],
        "progress": prog,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/overview")
def overview():
    return {
        "client": S.CLIENT,
        "today": S.TODAY,
        "systems": S.SYSTEMS,
        "queue": [
            {
                "id": p,
                "label": agent.mask(p),
                "drug": S.EHR[p]["order"]["drug"],
                "ship_due": S.PHARMACY[p]["ship_due"],
                "fill": S.PHARMACY[p]["fill"],
            }
            for p in S.EHR
        ],
        "checks": [{"id": i, "text": t, "owner": o, "blocking": i in engagement.BLOCKING} for i, t, o in engagement.CHECKS],
        "audiences": [
            {"id": k, "label": v["label"], "title": v["title"], "objective": v["objective"], "duration_min": v["duration_min"]}
            for k, v in session_brief.AUDIENCES.items()
        ],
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


@app.post("/api/inventory/confirm")
def confirm_inventory(c: SessionOnly):
    s = session(c.session)
    if not s["inventory_confirmed"]:
        s["inventory_confirmed"] = True
        s["audit"].add("inventory", "4 systems mapped and confirmed with the client")
    return {"ok": True, "confirmed": True}


@app.get("/api/design")
def get_design(session_id: str):
    s = session(session_id)
    return {"architecture": design.architecture(), "design": design.evaluate_design(s["decisions"])}


@app.post("/api/design/decide")
def decide(d: Decision):
    if design.option_for(d.decision, d.option) is None:
        raise HTTPException(422, "unknown decision or option")
    s = session(d.session)
    s["decisions"][d.decision] = d.option
    s["audit"].add("decision", f"{d.decision} = {d.option}")
    return {"design": design.evaluate_design(s["decisions"])}


@app.post("/api/integration/run")
def run_integration(c: SessionOnly):
    s = session(c.session)
    res = design.contract_checks()
    s["integration"] = res
    s["audit"].add("integration", f"{res['passed']} of {res['total']} contract checks passed")
    return res


@app.post("/api/golive")
def golive(c: Checks):
    s = session(c.session)
    valid_ids = {chk[0] for chk in engagement.CHECKS}
    s["golive_done"] = [i for i in c.done if i in valid_ids]
    return engagement.readiness(s["golive_done"])


@app.get("/api/engagement")
def get_engagement(session_id: str):
    return snapshot(session_id)["progress"]


@app.get("/api/readout")
def readout(session_id: str):
    snap = snapshot(session_id)
    cases = snap["investigated"]
    headline = (
        f"{snap['stuck']} of {cases} investigated refills {'was' if snap['stuck'] == 1 else 'were'} stuck; "
        f"{snap['approved']} {'fix' if snap['approved'] == 1 else 'fixes'} approved by a named person."
        if cases
        else "Investigate cases in the queue to build the readout."
    )
    return {
        "investigated": cases,
        "stuck": snap["stuck"],
        "actions_approved": snap["approved"],
        "causes": snap["causes"],
        "minutes_saved_estimate": snap["minutes_saved"],
        "headline": headline,
        "backlog": snap["backlog"],
    }


@app.post("/api/session_brief")
def session_brief_endpoint(b: BriefRequest):
    if b.audience not in session_brief.AUDIENCES:
        raise HTTPException(422, "unknown audience")
    s = session(b.session)
    if b.audience not in s["briefs"]:
        s["briefs"].add(b.audience)
        s["audit"].add("brief", f"{b.audience} session brief prepared")
    return session_brief.build(b.audience, snapshot(b.session))


@app.get("/api/audit")
def audit(session_id: str):
    s = session(session_id)
    return {"rows": s["audit"].rows, "valid": s["audit"].valid()}
