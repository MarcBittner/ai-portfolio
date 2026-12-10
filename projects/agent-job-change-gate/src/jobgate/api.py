import json
import re
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import audit, evals, llm, operations, planner, policy
from .service import APPROVERS, Refused, Workspace

app = FastAPI(title="agent-job-change-gate")
STATIC = Path(__file__).parent / "static"
MAX_WORKSPACES = 200
_spaces: OrderedDict[str, Workspace] = OrderedDict()
_spaces_lock = threading.Lock()


def space(session: str) -> Workspace:
    key = session if re.fullmatch(r"[A-Za-z0-9-]{1,64}", session) else "shared"
    with _spaces_lock:
        ws = _spaces.pop(key, None) or Workspace()
        _spaces[key] = ws
        while len(_spaces) > MAX_WORKSPACES:
            _spaces.popitem(last=False)
        return ws


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, status_code=e.status)


class AskIn(BaseModel):
    agent: str
    request: str = Field(min_length=3, max_length=300)
    use_model: bool = True


class ProposeIn(BaseModel):
    agent: str
    operations: list[dict]


class DecideIn(BaseModel):
    approver: str
    approve: bool = True


class RollbackIn(BaseModel):
    approver: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {
        "agents": policy.AGENTS,
        "approvers": APPROVERS,
        "operations": operations.OPERATIONS,
        "gateway": bool(llm.gateway_url()),
    }


@app.get("/api/state")
def state(x_session: str = Header("")):
    return space(x_session).state()


@app.post("/api/ask")
def ask(body: AskIn, request: Request, x_session: str = Header("")):
    ws = space(x_session)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    plan = planner.plan(body.request, ws.jobs, body.use_model, visitor)
    if not plan["ops"]:
        raise HTTPException(422, "No operation found. Name a job and what should change.")
    proposal = ws.propose(body.agent, plan["ops"], body.request)
    return {"proposal": proposal, "source": plan["source"], "note": plan["note"]}


@app.post("/api/proposals")
def propose(body: ProposeIn, x_session: str = Header("")):
    return space(x_session).propose(body.agent, body.operations)


@app.post("/api/proposals/{pid}/decision")
def decide(pid: str, body: DecideIn, x_session: str = Header("")):
    return space(x_session).decide(pid, body.approver, body.approve)


@app.post("/api/rollback")
def rollback(body: RollbackIn, x_session: str = Header("")):
    return space(x_session).rollback(body.approver)


@app.post("/api/audit/tamper")
def tamper(x_session: str = Header("")):
    """Edits a copy of the log, to show the check catching it. The real log is untouched."""
    log = [dict(e) for e in space(x_session).state()["log"]]
    if len(log) < 2:
        raise HTTPException(409, "propose a change first")
    log[1]["detail"] = "edited after the fact"
    return audit.verify(log)


@app.post("/api/reset")
def reset(x_session: str = Header("")):
    with _spaces_lock:
        _spaces.pop(x_session or "shared", None)
    return space(x_session).state()


@app.get("/api/eval")
def evaluate():
    return evals.run()


def _tools() -> list[dict]:
    op_schema = {
        "type": "object",
        "properties": {
            "op": {"enum": list(operations.OPERATIONS)},
            "job": {"type": "string"},
            "value": {},
        },
        "required": ["op", "job", "value"],
    }
    return [
        {
            "name": "list_jobs",
            "description": "Read the schedule: jobs, owners, dependencies, deadlines.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "propose_change",
            "description": "Propose changes. Policy decides: apply, wait for a person, or block. "
            + " ".join(f"{k}: {v['description']}" for k, v in operations.OPERATIONS.items()),
            "inputSchema": {
                "type": "object",
                "properties": {"operations": {"type": "array", "items": op_schema}},
                "required": ["operations"],
            },
        },
    ]


@app.post("/mcp")
def mcp(msg: dict, x_agent: str = Header("finance-ops-agent"), x_session: str = Header("")):
    """Minimal MCP over HTTP. There is deliberately no approve, apply or rollback tool."""
    rid, method = msg.get("id"), msg.get("method")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def error(code, message):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok(
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "agent-job-change-gate", "version": "0.1.0"},
            }
        )
    if method == "tools/list":
        return ok({"tools": _tools()})
    if method != "tools/call":
        return error(-32601, "method not found")
    name = params.get("name")
    args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
    ws = space(x_session)
    if name == "list_jobs":
        payload = ws.state()["jobs"]
    elif name == "propose_change":
        ops = args.get("operations")
        try:
            payload = ws.propose(x_agent, ops if isinstance(ops, list) else [])
        except Refused as e:
            return ok({"isError": True, "content": [{"type": "text", "text": str(e)}]})
    else:
        return error(-32602, f"unknown tool {name!r}")
    return ok({"content": [{"type": "text", "text": json.dumps(payload)}]})
