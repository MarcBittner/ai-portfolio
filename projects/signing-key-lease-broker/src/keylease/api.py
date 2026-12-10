from __future__ import annotations

import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from keylease import __version__, brief, llm
from keylease.broker import POLICY, Broker, first_bad_entry
from keylease.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="signing-key-lease-broker", version=__version__)
SESSIONS: dict[str, Broker] = {}
MAX_LOG = 400


class LeaseBody(BaseModel):
    service: str = Field(max_length=40)
    key: str = Field(max_length=40)
    ttl_s: int = Field(default=300, ge=1, le=86400)


class SignBody(BaseModel):
    lease: str = Field(max_length=20)
    caller: str = Field(max_length=40)
    payload: str = Field(default="transfer 0.000005 fee", max_length=200)
    advance_s: int = Field(default=0, ge=0, le=7200)


class ApproveBody(BaseModel):
    approver: str = Field(max_length=40)


def _b(sid: str) -> Broker:
    b = SESSIONS.get(sid)
    if b is None or len(b.log) > MAX_LOG:
        while len(SESSIONS) >= 50:
            SESSIONS.pop(next(iter(SESSIONS)))
        b = SESSIONS[sid] = Broker()
    return b


def _view(b: Broker) -> dict:
    with b.lock:
        return {"t": b.t, "versions": b.versions, "suspended": sorted(b.suspended),
                "leases": [{**x, "left_s": max(0, x["expires"] - b.t)} for x in b.leases.values()],
                "pending": [p for p in b.pending.values() if p["open"]],
                "log": b.log[-60:], "log_len": len(b.log), "bad_entry": first_bad_entry(b.log, b.head)}


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/policy")
def policy():
    return POLICY


@app.get("/api/eval")
def eval_table():
    return evaluate()


@app.get("/api/{sid}/state")
def state(sid: str):
    return _view(_b(sid))


@app.post("/api/{sid}/lease")
def lease(sid: str, body: LeaseBody):
    b = _b(sid)
    return {**b.request(body.service, body.key, body.ttl_s), "state": _view(b)}


@app.post("/api/{sid}/approve/{pid}")
def approve(sid: str, pid: str, body: ApproveBody):
    b = _b(sid)
    return {**b.approve(pid, body.approver), "state": _view(b)}


@app.post("/api/{sid}/sign")
def sign(sid: str, body: SignBody):
    b = _b(sid)
    return {**b.sign(body.lease, body.caller, body.payload, body.advance_s), "state": _view(b)}


@app.post("/api/{sid}/drill/{service}")
def drill(sid: str, service: str):
    b = _b(sid)
    try:
        r = b.revoke_drill(service)
    except KeyError:
        raise HTTPException(404, "unknown service") from None
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/note")
def note(sid: str, request: Request):
    b = _b(sid)
    if not b.drill:
        raise HTTPException(409, "run the revoke drill first")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return brief.write(b.drill, visitor)


@app.post("/api/{sid}/tamper")
def tamper(sid: str):
    """Edits a copy of the log, as an intruder with database access would, and verifies it."""
    b = _b(sid)
    with b.lock:
        log, head = copy.deepcopy(b.log), b.head
    target = next((e for e in log if e["action"] == "signed"), None)
    if not target:
        raise HTTPException(409, "nothing has been signed yet")
    before = target["actor"]
    target["actor"] = "webhook-worker" if before != "webhook-worker" else "ci-runner"
    return {"entry": target["seq"], "was": before, "now": target["actor"],
            "detected_at": first_bad_entry(log, head)}


@app.post("/api/{sid}/reset")
def reset(sid: str):
    SESSIONS.pop(sid, None)
    return _view(_b(sid))
