from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import core, data, llm

app = FastAPI(title="Team agent harness desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, core.Session] = OrderedDict()
LOCK = Lock()


def session(sid: str) -> core.Session:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", sid or ""):
        raise HTTPException(400, "x-session: 8 to 64 letters, digits or dashes")
    with LOCK:
        s = SESSIONS.pop(sid, None) or core.Session()
        SESSIONS[sid] = s
        while len(SESSIONS) > 200:
            SESSIONS.popitem(last=False)
    return s


def state(s: core.Session, team: str) -> dict:
    rule = core.RULES.get(team)
    return {
        "checks": core.checks(s), "broken": s.broken,
        "rule": {**rule, "value": s.rules[team]} if rule else None,
        "proposals": [p for p in s.proposals.values() if p["team"] == team],
        "audit": s.audit[-12:][::-1], "usage": {core.TEAMS[t]: u for t, u in s.usage.items()},
    }


@app.exception_handler(core.Refused)
def refused(_: Request, exc: core.Refused):
    return JSONResponse({"refused": str(exc)}, status_code=409)


class Ask(BaseModel):
    team: str = Field(pattern="^(finance|compliance|partnerships)$")
    question: str = Field(min_length=1, max_length=300)
    use_model: bool = False


class Decide(BaseModel):
    team: str = Field(pattern="^(finance|compliance|partnerships)$")
    proposal: str = Field(max_length=60)
    approve: bool


class Rule(BaseModel):
    team: str = Field(pattern="^(finance|compliance|partnerships)$")
    value: int


class Break(BaseModel):
    broken: bool


@app.get("/health")
def health():
    return {"ok": True, "model_available": llm.enabled()}


@app.get("/api/state")
def get_state(team: str = "finance", x_session: str = Header("")):
    if team not in core.TEAMS:
        raise HTTPException(400, "team: finance, compliance or partnerships")
    return state(session(x_session), team)


@app.post("/api/ask")
def ask(body: Ask, x_session: str = Header("")):
    s = session(x_session)
    name, by = core.choose(s, body.team, body.question, body.use_model, x_session)
    if not name:
        s.log(body.team, "agent", "no tool fits the question")
        out = {"refused": "No tool answers that, so nothing is made up. Try a question about settlement, review holds or partner fees."}
    else:
        try:
            out = core.run_tool(s, body.team, name, "agent")
        except core.Refused as e:
            out = {"refused": str(e), "tool": name}
    return {**out, "chosen_by": by, "state": state(s, body.team)}


@app.post("/api/decide")
def decide(body: Decide, x_session: str = Header("")):
    s = session(x_session)
    p = core.decide(s, body.team, body.proposal, body.approve)
    return {"proposal": p, "state": state(s, body.team)}


@app.post("/api/rule")
def rule(body: Rule, x_session: str = Header("")):
    s = session(x_session)
    core.set_rule(s, body.team, body.value)
    return {"state": state(s, body.team)}


@app.post("/api/data")
def break_data(body: Break, team: str = "finance", x_session: str = Header("")):
    s = session(x_session)
    core.break_data(s, body.broken)
    return {"state": state(s, team if team in core.TEAMS else "finance")}


def rpc(s: core.Session, team: str, msg: dict) -> dict:
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "team-agent-harness-desk", "version": "0.1.0"}}}
    if method == "ping":
        return {"result": {}}
    if method == "tools/list":
        return {"result": {"tools": [{"name": n, "description": t["description"],
                                      "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}
                                     for n, t in core.TOOLS.items() if t["team"] == team]}}
    if method == "tools/call":
        try:
            out = core.run_tool(s, team, str(params.get("name")), "mcp client")
        except core.Refused as e:
            return {"result": {"isError": True, "content": [{"type": "text", "text": str(e)}]}}
        return {"result": {"content": [{"type": "text", "text": json.dumps(out)}], "structuredContent": out}}
    return {"error": {"code": -32601, "message": "Method not found"}}


@app.post("/mcp/{team}")
async def mcp(team: str, request: Request, x_session: str = Header("mcp-shared-session")):
    if team not in core.TEAMS:
        raise HTTPException(404, "team: finance, compliance or partnerships")
    body = await request.body()
    if len(body) > 4096:
        raise HTTPException(413, "request too large")
    try:
        msg = json.loads(body)
        assert isinstance(msg, dict) and isinstance(msg.get("params") or {}, dict)
    except (ValueError, AssertionError):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}, 400)
    if "id" not in msg:
        return Response(status_code=202)
    return {"jsonrpc": "2.0", "id": msg["id"], **rpc(session(x_session), team, msg)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"teams": core.TEAMS, "day": data.YESTERDAY.isoformat(), "model_available": llm.enabled()}
