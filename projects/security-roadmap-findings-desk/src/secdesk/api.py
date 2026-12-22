from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, triage
from .core import Desk, Refused

app = FastAPI(title="Security roadmap and findings desk")
desk = Desk()


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(capacity: int = 24):
    return {**desk.summary(max(0, min(capacity, 60))), "findings": [desk.view(f) for f in desk.findings.values()],
            "drafts": desk.drafts, "log": desk.log, "engineers": data.ENGINEERS, "risk_owners": data.RISK_OWNERS,
            "today": data.TODAY.isoformat(), "sla": data.SLA_DAYS}


class Action(BaseModel):
    owner: str = ""
    tester: str = ""
    passed: bool = True
    approver: str = ""
    reason: str = Field("", max_length=300)
    days: int = 60
    reviewer: str = ""
    accept: bool = True


@app.post("/api/findings/{fid}/{step}")
def act(fid: str, step: str, a: Action, request: Request):
    if step == "assign":
        desk.assign(fid, a.owner)
    elif step == "ship":
        desk.ship(fid)
    elif step == "retest":
        desk.retest(fid, a.tester, a.passed)
    elif step == "escalate":
        desk.escalate(fid)
    elif step == "accept-risk":
        desk.accept_risk(fid, a.approver, a.reason, a.days)
    elif step == "draft":
        triage.draft(desk, fid, request.client.host if request.client else "")
    elif step == "decide":
        triage.decide(desk, fid, a.reviewer, a.accept, a.reason)
    else:
        return JSONResponse({"detail": "Unknown step"}, status_code=404)
    return {"ok": True}


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
