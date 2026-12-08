from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from copilot import __version__
from copilot.data import PRODUCTS, SAMPLES
from copilot.evaluate import evaluate
from copilot.pipeline import resolve

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="service-resolution-copilot", version=__version__)
SESSIONS: OrderedDict[str, dict] = OrderedDict()
ROLES = {"agent": {"send_reply"}, "team lead": {"send_reply", "dispatch_technician"}}
_eval_cache: dict = {}


class TicketReq(BaseModel):
    text: str
    product: str = ""
    model: bool = True


class DecideReq(BaseModel):
    ticket: str
    action: str
    role: str
    choice: str = "approve"


def session(request: Request) -> dict:
    sid = request.headers.get("x-session", "default")[:40]
    if sid not in SESSIONS:
        SESSIONS[sid] = {"tickets": {}, "audit": []}
        while len(SESSIONS) > 50:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def log(s: dict, what: str, detail: dict) -> None:
    prev = s["audit"][-1]["hash"] if s["audit"] else "genesis"
    body = {"n": len(s["audit"]) + 1, "at": time.strftime("%H:%M:%S"), "what": what, **detail}
    body["hash"] = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:12]
    s["audit"].append(body)


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {"products": PRODUCTS, "samples": SAMPLES}


@app.post("/api/tickets")
def submit(req: TicketReq, request: Request):
    if not req.text.strip() or len(req.text) > 1500:
        raise HTTPException(422, "ticket text must be 1 to 1500 characters")
    s = session(request)
    r = resolve(req.text, req.product, req.model, _visitor(request))
    tid = f"T-{len(s['tickets']) + 1:03d}"
    for a in r["actions"]:
        a["status"] = "pending" if a["needs_approval"] else "applied"
    r["id"] = tid
    s["tickets"][tid] = r
    log(s, "ticket", {"ticket": tid, "decision": r["decision"], "cases": [h["id"] for h in r["hits"][:2]],
                      "redactions": r["redactions"]})
    return r


@app.post("/api/decide")
def decide(req: DecideReq, request: Request):
    s = session(request)
    t = s["tickets"].get(req.ticket)
    act = next((a for a in (t or {}).get("actions", []) if a["kind"] == req.action), None)
    if not act:
        raise HTTPException(404, "no such pending action")
    if req.role not in ROLES:
        raise HTTPException(422, "role must be agent or team lead")
    if act["status"] != "pending":
        raise HTTPException(409, f"action already {act['status']}")
    if req.choice == "approve" and req.action not in ROLES[req.role]:
        log(s, "refused", {"ticket": req.ticket, "action": req.action, "role": req.role})
        raise HTTPException(403, f"the {req.role} role may not approve '{req.action}'; a team lead must")
    act["status"] = "applied (simulated)" if req.choice == "approve" else "rejected"
    log(s, act["status"], {"ticket": req.ticket, "action": req.action, "role": req.role})
    return {"actions": t["actions"], "audit": s["audit"]}


@app.get("/api/audit")
def audit(request: Request):
    return session(request)["audit"]


@app.get("/api/eval")
def eval_():
    if not _eval_cache:
        _eval_cache.update(evaluate())
    return _eval_cache
