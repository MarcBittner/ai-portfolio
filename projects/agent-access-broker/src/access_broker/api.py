from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from access_broker import __version__, engine, llm
from access_broker.broker import Audit, Broker
from access_broker.evaluate import evaluate
from access_broker.parse import parse
from access_broker.scenarios import SCENARIOS
from access_broker.world import AGENTS, HUMANS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-access-broker", version=__version__)
SESSIONS: dict[str, Broker] = {}
_eval: dict = {}


class ReqBody(BaseModel):
    agent: str
    text: str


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


class ExplainBody(BaseModel):
    kind: str
    detail: str


def _b(sid: str) -> Broker:
    if sid not in SESSIONS:
        while len(SESSIONS) >= 50:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = Broker()
    return SESSIONS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _view(b: Broker) -> dict:
    return {"t": b.t, "alerts": b.alerts, "suspended": [AGENTS[s]["name"] for s in b.suspended if s in AGENTS],
            "pending": [p for p in b.pending.values() if p["status"] == "pending"],
            "tokens": [{"jti": j, "sub": AGENTS[t["claims"]["sub"]]["name"], "aud": t["claims"]["aud"],
                        "scope": t["claims"]["scope"], "res": t["claims"]["res"],
                        "ttl_min": (t["claims"]["exp"] - t["claims"]["iat"]) // 60, "revoked": j in b.revoked,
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
            "scenarios": list(SCENARIOS)}


@app.get("/api/{sid}/state")
def state(sid: str):
    return _view(_b(sid))


@app.post("/api/{sid}/parse")
def parse_only(sid: str, body: ReqBody):
    return parse(body.agent, body.text)


@app.post("/api/{sid}/request")
def request_access(sid: str, body: ReqBody):
    b = _b(sid)
    r = b.request(parse(body.agent, body.text))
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
    b = _b(sid)
    r = SCENARIOS[name](b)
    r.pop("agent", None)
    return {**r, "state": _view(b)}


@app.post("/api/{sid}/reset")
def reset(sid: str):
    SESSIONS.pop(sid, None)
    return _view(_b(sid))


@app.post("/api/explain")
def explain(body: ExplainBody, request: Request):
    fallback = body.detail
    prompt = (f"You are an identity-security engineer. In two short sentences, explain this {body.kind} to a developer "
              f"and what they should do next: {body.detail}")
    return llm.chat("You explain access-control decisions plainly and never change them.", prompt, fallback,
                    _visitor(request), max_tokens=60)


@app.get("/api/eval")
def eval_table():
    if "r" not in _eval:
        t = time.monotonic()
        _eval["r"] = evaluate()
        _eval["r"]["seconds"] = round(time.monotonic() - t, 2)
    return _eval["r"]
