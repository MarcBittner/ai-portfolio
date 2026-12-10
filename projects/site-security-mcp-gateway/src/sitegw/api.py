from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import domain, evaluate, gateway, llm

app = FastAPI(title="Site security MCP gateway")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, gateway.Session] = OrderedDict()


def session(sid: str) -> gateway.Session:
    sid = sid[:64]
    if sid not in SESSIONS:
        SESSIONS[sid] = gateway.Session()
        while len(SESSIONS) > 100:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


class CallIn(BaseModel):
    agent: str
    tool: str
    args: dict = Field(default_factory=dict)


class TaskIn(BaseModel):
    agent: str
    task: str = Field(min_length=1, max_length=300)


class ApproveIn(BaseModel):
    approver: str


class SystemIn(BaseModel):
    system: str
    down: bool


def _agent(agent: str) -> str:
    if agent not in domain.AGENTS:
        raise HTTPException(422, "unknown agent")
    return agent


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"agents": domain.AGENTS, "tools": domain.TOOLS, "rules": domain.RULES, "approvers": domain.APPROVERS,
            "coverage": domain.coverage()}


@app.get("/api/demo-token/{agent}")
def demo_token(agent: str):
    """Demo only: a real gateway would take a workload identity, not hand tokens to a browser."""
    return {"token": gateway.token_for(_agent(agent))}


@app.post("/mcp")
async def mcp(request: Request, authorization: str = Header(""), x_session: str = Header("mcp")):
    agent = gateway.agent_from(authorization.removeprefix("Bearer ").strip())
    if agent is None:
        return JSONResponse({"error": "missing or invalid agent token"}, 401, {"WWW-Authenticate": "Bearer"})
    try:
        msg = await request.json()
        method, rid = msg["method"], msg.get("id")
        params = msg.get("params") or {}
        if not isinstance(method, str) or not isinstance(params, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError, AttributeError):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}, 400)
    if rid is None:
        return Response(status_code=202)

    def reply(result: dict):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    if method == "initialize":
        return reply({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "site-security-mcp-gateway", "version": "0.1.0"}})
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": [{"name": n, "description": domain.TOOLS[n]["description"], "inputSchema": domain.TOOLS[n]["inputSchema"]}
                                for n in domain.AGENTS[agent]["tools"]]})
    if method == "tools/call":
        args = params.get("arguments") or {}
        if not isinstance(params.get("name"), str) or not isinstance(args, dict):
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "invalid params"}}
        out = session(x_session).call(agent, params["name"], args)
        body = {k: out[k] for k in ("decision", "reasons", "result", "approval_id") if k in out}
        return reply({"content": [{"type": "text", "text": f"{out['decision']}: " + (" ".join(r["why"] for r in out["reasons"]) or "ok")}],
                      "structuredContent": body, "isError": out["decision"] != "allow"})
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}}


@app.post("/api/call")
def call(body: CallIn, x_session: str = Header("web")):
    return session(x_session).call(_agent(body.agent), body.tool, body.args)


@app.post("/api/task")
def task(body: TaskIn, request: Request, x_session: str = Header("web")):
    agent = _agent(body.agent)
    fwd = request.headers.get("x-forwarded-for", "")
    plan = llm.plan(agent, body.task, fwd.split(",")[-1].strip())
    return {"plan": plan, "outcome": session(x_session).call(agent, plan["tool"], plan["args"])}


@app.post("/api/approve/{hold_id}")
def approve(hold_id: str, body: ApproveIn, x_session: str = Header("web")):
    try:
        return session(x_session).approve(hold_id, body.approver)
    except KeyError as exc:
        raise HTTPException(404, "nothing waiting under that id") from exc
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc


@app.post("/api/system")
def system(body: SystemIn, x_session: str = Header("web")):
    if body.system not in domain.SYSTEMS:
        raise HTTPException(422, "unknown system")
    s = session(x_session)
    (s.down.add if body.down else s.down.discard)(body.system)
    return {"down": sorted(s.down)}


@app.get("/api/log")
def log(x_session: str = Header("web")):
    s = session(x_session)
    return {"entries": s.log[-30:], "chain_ok": s.chain_ok(), "tainted": sorted(s.tainted), "down": sorted(s.down)}


@app.post("/api/reset")
def reset(x_session: str = Header("web")):
    SESSIONS.pop(x_session[:64], None)
    return {"ok": True}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
