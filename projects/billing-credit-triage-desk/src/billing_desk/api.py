from __future__ import annotations

import copy
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, evals, llm, mcp
from .data import ACCOUNTS, APPROVAL_LIMIT, BASELINE, TICKETS

app = FastAPI(title="Billing credit triage desk")
STATIC = Path(__file__).parent / "static"
# One ledger per browser so one visitor's approval does not change another's demo.
SESSIONS: OrderedDict[str, dict] = OrderedDict()


def _session(sid: str) -> dict:
    s = SESSIONS.get(sid)
    if s is None:
        s = SESSIONS[sid] = {"proposals": {}, "log": [], "audit": [], "credited": set()}
        while len(SESSIONS) > 300:
            SESSIONS.popitem(last=False)
    return s


def _audit(s: dict, event: str, detail: str) -> None:
    s["audit"].append({"at": time.strftime("%H:%M:%S", time.gmtime()), "event": event, "detail": detail})
    del s["audit"][:-50]


class TriageIn(BaseModel):
    session: str = Field(min_length=1, max_length=64)
    account: str
    text: str = Field(min_length=3, max_length=2000)


class DecideIn(BaseModel):
    session: str = Field(min_length=1, max_length=64)
    approve: bool
    role: str = Field("support agent", pattern="^(support agent|billing lead)$")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/samples")
def samples() -> dict:
    return {"tickets": TICKETS, "accounts": {k: v["name"] for k, v in ACCOUNTS.items()}, "limit": APPROVAL_LIMIT}


@app.post("/api/triage")
def triage(body: TriageIn, request: Request) -> dict:
    if body.account not in ACCOUNTS:
        raise HTTPException(404, "no such account")
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    s = _session(body.session)
    start = time.perf_counter()
    out = core.triage(body.text, body.account, visitor)
    if (body.account, out["category"]) in s["credited"]:
        account = copy.deepcopy(ACCOUNTS[body.account])
        account["credited"] = [out["category"]]
        out["amount"], out["evidence"] = core.compute_credit(out["category"], account)
        out.update(status="needs_person", reply=core.reply_template(out["category"], 0.0))
    pid = uuid.uuid4().hex[:8]
    out["id"] = pid
    out["agent_seconds"] = round(time.perf_counter() - start, 1)
    if out["status"] == "needs_approval":
        s["proposals"] = {k: v for k, v in s["proposals"].items() if (v["account"], v["category"]) != (out["account"], out["category"])}
        s["proposals"][pid] = {**out, "proposed_at": time.monotonic()}
    _audit(s, "proposed" if out["amount"] else "sent to a person", f"{out['account']} {out['category']} ${out['amount']:,.2f}")
    return out


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: DecideIn) -> dict:
    s = _session(body.session)
    p = s["proposals"].get(pid)
    if p is None:
        raise HTTPException(409, "nothing waiting for approval under this id")
    if body.approve and p["amount"] > APPROVAL_LIMIT and body.role != "billing lead":
        _audit(s, "approval refused", f"{body.role} cannot approve ${p['amount']:,.2f}")
        raise HTTPException(403, f"over ${APPROVAL_LIMIT:,.0f}: only a billing lead can approve this")
    del s["proposals"][pid]
    if body.approve:
        s["credited"].add((p["account"], p["category"]))
    status = "credit issued (simulated)" if body.approve else "rejected"
    after = round((p["agent_seconds"] + time.monotonic() - p["proposed_at"]) / 60, 1)
    before = BASELINE[p["category"]]["minutes"]
    s["log"].append({"account": p["account_name"], "category": p["category"], "amount": p["amount"], "outcome": status, "before_min": before, "after_min": after})
    del s["log"][:-50]
    _audit(s, status, f"{p['account']} ${p['amount']:,.2f} by {body.role}")
    return {"status": status, "before_min": before, "after_min": after}


@app.get("/api/log")
def log(session: str) -> dict:
    s = SESSIONS.get(session, {"log": [], "audit": []})
    return {"log": s["log"][::-1], "audit": s["audit"][::-1][:12]}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [core.business_case(c) for c in BASELINE]


@app.get("/api/cases/{category}")
def case(category: str, tickets: int, minutes: float) -> dict:
    if category not in BASELINE or not (0 <= tickets <= 100000 and 0 <= minutes <= 600):
        raise HTTPException(422, "unknown category or out of range")
    return core.business_case(category, tickets, minutes)


@app.get("/api/eval")
def eval_() -> dict:
    return evals.run()


@app.post("/mcp")
def mcp_endpoint(msg: dict) -> dict:
    return mcp.handle(msg)
