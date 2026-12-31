import json
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, engine

app = FastAPI(title="Agent context fabric", docs_url="/docs", redoc_url=None)
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, dict] = OrderedDict()


def session(sid: str) -> dict:
    sid = sid[:64] or "shared"
    if sid not in SESSIONS:
        SESSIONS[sid] = engine.new_state()
        while len(SESSIONS) > 300:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


@app.exception_handler(engine.Refused)
def refused(_: Request, exc: engine.Refused):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 20000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


class Ask(BaseModel):
    agent: str = Field(max_length=40)
    ask: str = Field(min_length=1, max_length=300)


class Config(BaseModel):
    retrieval: str = Field(pattern="^(keyword|planned)$")
    top_k: int = Field(ge=1, le=6)
    token_budget: int = Field(ge=100, le=4000)
    follow_joins: bool
    mask_pii: bool
    approval_over_usd: int = Field(ge=0, le=engine.CREDIT_CAP_USD)
    prompt_version: str = Field(max_length=40)


class Action(BaseModel):
    agent: str = Field(max_length=40)
    tool: str = Field(max_length=40)
    card_id: str = Field(max_length=20)
    amount: float = Field(default=0, ge=0, le=100000, allow_inf_nan=False)


class Decision(BaseModel):
    id: int
    approve: bool


class Change(BaseModel):
    change: str = Field(max_length=20)


def snapshot(state):
    return {"config": state["config"], "history": state["history"], "actions": state["actions"],
            "log": state["log"][-12:], "tables": state["tables"],
            "cards": state["rows"]["payments.fleet_cards"] and [
                {"card_id": r[0], "state": r[3]} for r in state["rows"]["payments.fleet_cards"]]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"agents": {k: v["label"] for k, v in data.AGENTS.items()},
            "asks": [{"agent": c["agent"], "ask": c["ask"]} for c in data.EVALS],
            "changes": {k: v["label"] for k, v in data.SCHEMA_CHANGES.items()}}


@app.get("/api/state")
def state(x_session: str = Header("")):
    return snapshot(session(x_session))


@app.post("/api/reset")
def reset(x_session: str = Header("")):
    SESSIONS.pop(x_session[:64] or "shared", None)
    return snapshot(session(x_session))


@app.post("/api/retrieve")
def retrieve(body: Ask, x_session: str = Header("")):
    return engine.retrieve(session(x_session), body.agent, body.ask)


@app.post("/api/actions")
def actions(body: Action, x_session: str = Header("")):
    s = session(x_session)
    engine.propose(s, body.agent, body.tool, body.card_id, body.amount)
    return snapshot(s)


@app.post("/api/decide")
def decide(body: Decision, x_session: str = Header("")):
    s = session(x_session)
    engine.decide(s, body.id, body.approve)
    return snapshot(s)


@app.post("/api/gate")
def gate(body: Config, x_session: str = Header("")):
    s = session(x_session)
    return {"proposed": engine.evaluate(s, body.model_dump()), "running": engine.evaluate(s, s["config"])}


@app.post("/api/merge")
def merge(body: Config, x_session: str = Header("")):
    s = session(x_session)
    out = engine.merge(s, body.model_dump())
    return {**out, "state": snapshot(s)}


@app.post("/api/hand-edit")
def hand_edit(x_session: str = Header("")):
    s = session(x_session)
    engine.hand_edit(s)
    return snapshot(s)


@app.post("/api/reconcile")
def reconcile(x_session: str = Header("")):
    s = session(x_session)
    drift = engine.reconcile(s)
    return {"drift": drift, "state": snapshot(s)}


@app.post("/api/schema")
def schema(body: Change, x_session: str = Header("")):
    s = session(x_session)
    out = engine.evolve(s, body.change)
    return {"applied": out, "report": engine.evaluate(s, s["config"]), "state": snapshot(s)}


TOOLS = {
    "search_context": {"description": "Find the data this agent may use for a question.",
                       "inputSchema": {"type": "object", "properties": {"ask": {"type": "string"}},
                                       "required": ["ask"]}},
    "freeze_card": {"description": "Freeze a card. A person must approve.",
                    "inputSchema": {"type": "object", "properties": {"card_id": {"type": "string"}},
                                    "required": ["card_id"]}},
    "issue_credit": {"description": "Credit a card. Large amounts wait for a person.",
                     "inputSchema": {"type": "object", "properties": {"card_id": {"type": "string"},
                                                                      "amount": {"type": "number"}},
                                     "required": ["card_id", "amount"]}},
}


@app.post("/mcp")
async def mcp(request: Request, x_session: str = Header(""), x_agent: str = Header("fleet-support")):
    def error(rid, code, message):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    try:
        msg = json.loads(await request.body())
        rid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        assert isinstance(method, str) and isinstance(params, dict)
    except (ValueError, AttributeError, AssertionError):
        return error(None, -32700, "not a JSON-RPC request")
    if x_agent not in data.AGENTS:
        return error(rid, -32001, "unknown agent")
    if "id" not in msg:
        return Response(status_code=202)
    allowed = data.AGENTS[x_agent]["tools"]
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "agent-context-fabric", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": n, **TOOLS[n]} for n in allowed]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in allowed:
            return error(rid, -32602, "this agent has no such tool")
        state = session(x_session or secrets.token_hex(8))
        try:
            if name == "search_context":
                out = engine.retrieve(state, x_agent, str(args.get("ask", ""))[:300])
                out.pop("spans")
            else:
                out = engine.propose(state, x_agent, name, str(args.get("card_id", "")),
                                     float(args.get("amount") or 0))
            result = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
        except (engine.Refused, ValueError, TypeError, AttributeError) as exc:
            result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        return error(rid, -32601, "method not found")
    return {"jsonrpc": "2.0", "id": rid, "result": result}
