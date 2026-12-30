"""HTTP surface: an MCP-style JSON-RPC endpoint behind the gate, plus the page that drives it. State is in memory."""

from __future__ import annotations

import json
import secrets
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from agentgate import core

STATIC = Path(__file__).parent / "static"
MAX_BODY = 4000
app = FastAPI(title="agent-connector-gate")
sessions: dict[str, core.Session] = {}


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


class EnvIn(BaseModel):
    mail_domain: str = Field("harbor.example", min_length=3, max_length=80)
    refund_limit_cents: int = Field(20_000, ge=1, le=10_000_000)
    tainted_action: str = Field("hold", pattern="^(hold|deny)$")


class Decision(BaseModel):
    seq: int
    approve: bool


def _session(sid: str) -> core.Session:
    if sid not in sessions:
        raise HTTPException(404, "unknown or expired session; start a new one")
    return sessions[sid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/envs")
def envs() -> dict:
    return {k: asdict(v) for k, v in core.ENVS.items()}


@app.post("/api/session")
def new_session(env: EnvIn) -> dict:
    sid = secrets.token_urlsafe(12)
    sessions[sid] = core.Session(env=core.Env(env.mail_domain.lower(), env.refund_limit_cents, env.tainted_action))
    while len(sessions) > 500:
        sessions.pop(next(iter(sessions)))
    return {"id": sid}


def _rpc_error(rid: object, code: int, message: str, status: int = 200) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}, status)


@app.post("/mcp/{sid}")
async def mcp(sid: str, request: Request):
    auth = request.headers.get("authorization", "")
    if auth != f"Bearer {core.TOKEN}":
        why = "no Authorization header" if not auth else "header is not 'Bearer <token>'" if not auth.startswith("Bearer ") else "token is not the one this gate accepts"
        return _rpc_error(None, -32001, f"401: {why}. Send 'Authorization: Bearer {core.TOKEN}'.", 401)
    s = _session(sid)
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            return _rpc_error(None, -32600, f"request is over {MAX_BODY} bytes", 413)
    try:
        msg = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        return _rpc_error(None, -32700, f"not valid JSON: {exc}")
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return _rpc_error(None, -32600, 'message must be an object with "jsonrpc": "2.0"')
    rid = msg.get("id") if isinstance(msg.get("id"), (str, int)) else None
    if msg.get("method") == "tools/list":
        tools = [{"name": n, "description": d, "inputSchema": {"type": "object", "required": list(a), "properties": {k: {"type": "integer" if t is int else "string"} for k, t in a.items()}}} for n, (d, a) in core.TOOLS.items()]
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": tools}}
    if msg.get("method") != "tools/call":
        return _rpc_error(rid, -32601, "method must be tools/list or tools/call")
    try:
        name, args = core.parse_call(msg.get("params"))
        gate = core.call(s, name, args)
    except core.BadCall as exc:
        return _rpc_error(rid, -32602, str(exc))
    text = gate["result"] if gate["decision"] == "allow" else f"Not run ({gate['decision']}). {gate['advice']}"
    return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": text}], "isError": gate["decision"] != "allow", "gate": gate}}


@app.get("/api/session/{sid}")
def state(sid: str) -> dict:
    s = _session(sid)
    return {"records": s.records, "held": sorted(s.held), "tainted_by": s.tainted_by, "broken_at": core.broken_at(s.records)}


@app.post("/api/session/{sid}/decide")
def decide(sid: str, d: Decision) -> dict:
    try:
        return core.settle(_session(sid), d.seq, d.approve)
    except core.BadCall as exc:
        raise HTTPException(409, str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(409, "that call is not waiting for a decision") from exc


@app.post("/api/session/{sid}/tamper")
def tamper(sid: str) -> dict:
    s = _session(sid)
    if not s.records:
        raise HTTPException(409, "send a call first")
    r = s.records[0]
    r["decision"] = "allow" if r["decision"] != "allow" else "deny"
    return {"changed": r["seq"], "broken_at": core.broken_at(s.records)}


@app.get("/api/session/{sid}/events", response_class=PlainTextResponse)
def events(sid: str) -> str:
    return "".join(json.dumps(core.siem_event(r)) + "\n" for r in _session(sid).records)


@app.get("/api/session/{sid}/test/{seq}", response_class=PlainTextResponse)
def test_case(sid: str, seq: int) -> str:
    try:
        return core.repro_test(_session(sid), seq)
    except KeyError as exc:
        raise HTTPException(404, "no tool call with that number") from exc


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
