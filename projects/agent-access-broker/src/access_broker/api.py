from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from access_broker import __version__, engine, llm
from access_broker.broker import Audit, Broker
from access_broker.evaluate import evaluate
from access_broker.parse import parse
from access_broker.scenarios import SCENARIOS
from access_broker.world import AGENTS, HUMANS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-access-broker", version=__version__)
MAX_SESSIONS = 50
SESSIONS: dict[str, Broker] = {}
_lock = threading.Lock()
_eval: dict = {}


class ReqBody(BaseModel):
    agent: str
    text: str = Field(max_length=500)


class ApproveBody(BaseModel):
    approver: str
    choice: str = "approve"


class CallBody(BaseModel):
    jti: str
    as_workload: str | None = None
    tool: str
    action: str
    resource: str
    advance_s: int = 0


def _b(sid: str) -> Broker:
    with _lock:
        b = SESSIONS.pop(sid, None) or Broker()
        while len(SESSIONS) >= MAX_SESSIONS:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = b  # last in the dict means used most recently
        return b


def _fresh(sid: str) -> Broker:
    with _lock:
        SESSIONS.pop(sid, None)
    return _b(sid)


def _parse(body: ReqBody) -> dict:
    try:
        return parse(body.agent, body.text)
    except KeyError:
        raise HTTPException(404, "unknown agent") from None


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _view(b: Broker) -> dict:
    return {"t": b.t, "alerts": b.alerts, "suspended": [AGENTS[s]["name"] for s in b.suspended if s in AGENTS],
            "pending": [p for p in b.pending.values() if p["status"] == "pending"],
            "tokens": [{"jti": j, "sub": AGENTS[t["claims"]["sub"]]["name"], "aud": t["claims"]["aud"],
                        "scope": t["claims"]["scope"], "res": t["claims"]["res"],
                        "ttl_min": (t["claims"]["exp"] - t["claims"]["iat"]) // 60, "revoked": j in b.revoked, "expired": b.t >= t["claims"]["exp"],
                        "approved_by": t["claims"]["approved_by"]} for j, t in b.tokens.items()],
            "audit": b.audit.entries[-40:], "chain_ok": Audit.verify(b.audit.entries), "chain_len": len(b.audit.entries),
            "invariants": b.invariants()}


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/world")
def world():
    return {"agents": [{"id": k, **v} for k, v in AGENTS.items()], "humans": HUMANS, "policy": engine.POLICY,
            "scenarios": list(SCENARIOS), "gateway": bool(llm.gateway_url())}


@app.get("/api/{sid}/state")
def state(sid: str):
    return _view(_b(sid))


@app.post("/api/{sid}/parse")
def parse_only(sid: str, body: ReqBody):
    return _parse(body)


@app.post("/api/{sid}/request")
def request_access(sid: str, body: ReqBody):
    b = _b(sid)
    r = b.request(_parse(body))
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/approve/{pid}")
def approve(sid: str, pid: str, body: ApproveBody):
    b = _b(sid)
    r = b.approve(pid, body.approver, body.choice)
    if "error" in r:
        return JSONResponse({"detail": r["error"], "state": _view(b)}, status_code=r["status"])
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/call")
def call(sid: str, body: CallBody):
    b = _b(sid)
    t = b.tokens.get(body.jti)
    if not t:
        raise HTTPException(404, "unknown token")
    caller = body.as_workload or t["claims"]["sub"]
    r = b.call(t["token"], caller, body.tool, body.action, body.resource, max(0, min(body.advance_s, 7200)))
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/revoke/{name}")
def revoke(sid: str, name: str):
    b = _b(sid)
    sidn = next((k for k, v in AGENTS.items() if v["name"] == name), None)
    if not sidn:
        raise HTTPException(404, "unknown agent")
    n = b.revoke_agent(sidn, "manual: operator revoke")
    return {"revoked": n, "state": _view(b)}


@app.post("/api/{sid}/scenario/{name}")
def scenario(sid: str, name: str):
    if name not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    b = _fresh(sid)
    r = SCENARIOS[name](b)
    r.pop("agent", None)
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/reset")
def reset(sid: str):
    return _view(_fresh(sid))


@app.post("/api/{sid}/explain")
def explain(sid: str, request: Request):
    d = _b(sid).last
    if not d:
        raise HTTPException(409, "there is no decision to explain yet")
    fallback = f"{d['decision'].replace('_', ' ')} by rule {d['rule']}: {d['reason']}"
    prompt = (f"You are an identity-security engineer. In two short sentences, explain this decision to a developer "
              f"and what they should do next. Use only these facts and add no others: {fallback}")
    return llm.chat("You explain access-control decisions plainly and never change them.", prompt, fallback,
                    _visitor(request), max_tokens=60)


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval:
        _eval["r"] = evaluate()
    return _eval["r"]
