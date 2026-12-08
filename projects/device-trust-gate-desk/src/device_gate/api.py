from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from device_gate import __version__, llm, remediate, tf
from device_gate.checks import REQUIRED, matrix
from device_gate.data import APPROVERS, APPS, AS_OF, EXCEPTIONS, USERS
from device_gate.evaluate import evaluate
from device_gate.gate import GateError, Tenant

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="device-trust-gate-desk", version=__version__)
TENANTS: OrderedDict[str, Tenant] = OrderedDict()


class SigninReq(BaseModel):
    user: str
    app: str


class ScanReq(BaseModel):
    verifier: bool = True


class DecideReq(BaseModel):
    approver: str
    choice: str = "approve"
    change_ref: str = ""


class ModeReq(BaseModel):
    approver: str
    mode: str
    change_ref: str = ""


class HookReq(BaseModel):
    device: str
    state: str


@app.exception_handler(GateError)
def _gate_error(_, e: GateError):
    return JSONResponse({"detail": e.reason}, status_code=e.status)


def tenant(request: Request) -> Tenant:
    sid = request.headers.get("x-session", "default")[:40]
    if sid not in TENANTS:
        TENANTS[sid] = Tenant()
        while len(TENANTS) > 50:
            TENANTS.popitem(last=False)
    TENANTS.move_to_end(sid)
    return TENANTS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(request: Request):
    t = tenant(request)
    rows = matrix(t.t)
    counts = {"allow": 0, "step_up": 0, "block": 0}
    for r in rows:
        counts[r["decision"]] += 1
    return {"as_of": AS_OF, "mode": t.mode, "scanned": t.scanned, "counts": counts,
            "users": {u: v["name"] for u, v in USERS.items()},
            "user_apps": {u: v["apps"] for u, v in USERS.items()},
            "apps": APPS, "required": {str(k): list(v) for k, v in REQUIRED.items()},
            "approvers": APPROVERS, "exceptions": EXCEPTIONS,
            "sig": {f"{r['user']}:{r['app']}": r["decision"] for r in rows},
            "devices": t.t["devices"], "tickets": list(t.tickets.values())}


@app.post("/api/reset")
def reset(request: Request):
    sid = request.headers.get("x-session", "default")[:40]
    TENANTS[sid] = Tenant()
    return {"ok": True}


@app.post("/api/scan")
def scan(req: ScanReq, request: Request):
    t = tenant(request)
    res = t.run_scan(req.verifier)
    return {"findings": res, "raw": len(res), "verified": sum(r["verdict"] == "verified" for r in res),
            "tickets": list(t.tickets.values())}


@app.post("/api/signin")
def signin(req: SigninReq, request: Request):
    try:
        return tenant(request).signin(req.user, req.app)
    except KeyError as e:
        raise GateError(404, str(e)) from e


@app.post("/api/signin/explain")
def explain(req: SigninReq, request: Request):
    r = tenant(request).signin(req.user, req.app)
    facts = "; ".join(f"{x['check']}: {x['why']}" for x in r["reasons"]) or "all required checks pass"
    name = USERS[req.user]["name"]
    fallback = (f"{name} is {r['decision'].replace('_', ' ')}ed for {req.app} (tier {r['tier']}): {facts}."
                if r["decision"] != "allow" else f"{name} may open {req.app}: {facts}.")
    out = llm.chat("You explain access decisions to an IT helpdesk agent in two plain sentences. "
                   "Use only the facts given. No lists.",
                   f"Decision for {name} opening {req.app} (tier {r['tier']}): {r['decision']}. Facts: {facts}.",
                   fallback, _visitor(request), max_tokens=90)
    return {**out, "decision": r["decision"]}


@app.post("/api/tickets/{tid}/draft")
def draft(tid: str, request: Request):
    t = tenant(request)
    if tid not in t.tickets:
        raise GateError(404, "unknown ticket")
    tk = t.tickets[tid]
    tk["note"] = remediate.draft_note(tk, _visitor(request))
    return tk["note"]


@app.post("/api/tickets/{tid}/decide")
def decide(tid: str, req: DecideReq, request: Request):
    return tenant(request).decide_ticket(tid, req.approver, req.choice, req.change_ref)


@app.get("/api/enforcement")
def enforcement(request: Request):
    return tenant(request).simulate_enforcement()


@app.post("/api/enforcement")
def set_mode(req: ModeReq, request: Request):
    return tenant(request).set_mode(req.approver, req.mode, req.change_ref)


@app.post("/api/webhooks/intune")
def webhook(req: HookReq, request: Request):
    return tenant(request).webhook(req.device, req.state)


@app.get("/api/policy.tf", response_class=PlainTextResponse)
def policy_tf():
    return tf.render()


@app.get("/api/evidence.json")
def evidence(request: Request):
    return JSONResponse(tenant(request).evidence())


@app.get("/api/audit")
def audit(request: Request):
    return tenant(request).audit


@app.get("/api/eval")
def eval_():
    return evaluate()


@app.get("/api/eval.json", include_in_schema=False)
def eval_json():
    return PlainTextResponse(json.dumps(evaluate(), indent=2))
