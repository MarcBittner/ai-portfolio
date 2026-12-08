from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, ai, assets, evaluate
from .desk import Desk
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="jsm-service-desk-agent", version=__version__)
DESK = Desk()


class TriageReq(BaseModel):
    text: str = Field(min_length=3, max_length=600)
    reporter: str = Field(default="alice", max_length=20)


class ApproveReq(BaseModel):
    approver: str
    choice: str = "approve"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/triage")
def triage_ticket(req: TriageReq):
    return DESK.add(req.text, req.reporter.lower())


def _ticket(tid: str):
    return next((t for t in DESK.tickets if t["id"] == tid and t.get("detail")), None)


@app.post("/api/tickets/{tid}/ai")
def ticket_ai(tid: str, request: Request):
    t = _ticket(tid)
    if not t:
        return JSONResponse({"detail": "unknown ticket"}, status_code=404)
    v = _visitor(request)
    d = t["detail"]
    return {"opinion": ai.second_opinion(d["summary"], d["triage"]["type"], v), "reply": ai.reply(d, v)}


@app.post("/api/tickets/{tid}/approval")
def approval(tid: str, req: ApproveReq):
    r = DESK.approve(tid, req.approver.lower(), req.choice)
    if not r["ok"]:
        return JSONResponse({"detail": r["error"]}, status_code=r["status"])
    return r


@app.get("/api/tickets")
def tickets():
    return {"tickets": DESK.summary(), "audit": DESK.audit}


@app.get("/api/assets/audit")
def assets_audit():
    return {"count": len(assets.audit()), "issues": assets.audit()}


@app.get("/api/eval")
def eval_run():
    return evaluate.run()


@app.post("/api/reset")
def reset():
    global DESK
    DESK = Desk()
    return {"ok": True}
