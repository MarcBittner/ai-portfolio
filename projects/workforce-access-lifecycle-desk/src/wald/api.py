from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, ai, audit, data, evaluate, incident
from .desk import Desk
from .llm import gateway_url
from .samples import SAMPLES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="workforce-access-lifecycle-desk", version=__version__)
DESK = Desk()


def _warm() -> None:
    """Identical guided prompts are cached by the gateway; replaying them makes the first visitor's clicks quick."""
    d = Desk()
    for i, s in enumerate(SAMPLES):
        v = f"warmup-{i // 3}"
        r = d.handle(s["text"], s["requester"])
        ai.second_opinion(r["text"], r["kind"], v)
        ai.explain_request(r, v)
    for inc in incident.INCIDENTS.values():
        ai.explain_incident(inc, incident.analyze(inc), "warmup-inc")


@app.on_event("startup")
def _startup() -> None:
    if gateway_url():
        threading.Thread(target=_warm, daemon=True).start()


class TicketReq(BaseModel):
    text: str = Field(min_length=3, max_length=500)
    requester: str = Field(default="dana", max_length=20)


class DecideReq(BaseModel):
    approver: str = Field(max_length=20)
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


@app.get("/api/tenant")
def tenant():
    return {"today": data.TODAY, "roles": {r: sorted(a) for r, a in data.ROLES.items()},
            "users": [{"name": u["name"], "role": u["role"], "status": u["status"], "country": u["country"]}
                      for u in data.USERS]}


@app.post("/api/tickets")
def open_ticket(req: TicketReq):
    return DESK.handle(req.text, req.requester)


def _req(rid: str):
    return next((r for r in DESK.requests if r["id"] == rid), None)


@app.post("/api/tickets/{rid}/ai")
def ticket_ai(rid: str, request: Request):
    r = _req(rid)
    if not r:
        return JSONResponse({"detail": "unknown request"}, status_code=404)
    v = _visitor(request)
    return {"opinion": ai.second_opinion(r["text"], r["kind"], v), "explanation": ai.explain_request(r, v)}


@app.post("/api/tickets/{rid}/decide")
def decide(rid: str, req: DecideReq):
    out = DESK.decide(rid, req.approver, req.choice)
    if not out["ok"]:
        return JSONResponse({"detail": out["error"]}, status_code=out["status"])
    return out


@app.get("/api/tickets")
def tickets():
    return {"tickets": DESK.summary(), "audit": DESK.audit}


@app.get("/api/audit")
def run_audit():
    f = audit.run()
    return {"summary": audit.summary(f), "findings": f}


@app.get("/api/incidents")
def incidents():
    return [{"id": k, "title": v["title"]} for k, v in incident.INCIDENTS.items()]


@app.post("/api/incidents/{iid}/analyze")
def analyze(iid: str, request: Request):
    inc = incident.INCIDENTS.get(iid)
    if not inc:
        return JSONResponse({"detail": "unknown incident"}, status_code=404)
    a = incident.analyze(inc)
    return {"analysis": a, "review": incident.review(inc, a),
            "explanation": ai.explain_incident(inc, a, _visitor(request))}


@app.get("/api/eval")
def eval_run():
    return evaluate.run()


@app.post("/api/reset")
def reset():
    global DESK
    DESK = Desk()
    return {"ok": True}
