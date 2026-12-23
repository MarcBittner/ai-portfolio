import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import Hub, Refused, verify

WEB = Path(__file__).parent / "web"
app = FastAPI(title="department-agent-hub")
hub = Hub()


class Goal(BaseModel):
    playbook: str = "pilot"
    customer_region: str = "CN"
    requester: str = "omar"


class Decision(BaseModel):
    person: str
    approve: bool = True


class Switch(BaseModel):
    on: bool
    person: str = "noor"


@app.exception_handler(Refused)
def refused(_request: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return hub.state()


@app.post("/api/reset")
def reset():
    hub.reset()
    return hub.state()


@app.post("/api/goals")
def goals(goal: Goal):
    hub.break_down(goal.playbook, goal.customer_region, goal.requester)
    return hub.state()


@app.post("/api/tasks/{key}/decision")
def decision(key: str, body: Decision):
    hub.decide(key, body.person, body.approve)
    return hub.state()


@app.post("/api/models/{model_id}")
def model(model_id: str, body: Switch):
    hub.set_model(model_id, body.on, body.person)
    return hub.state()


@app.get("/api/audit.csv")
def audit_csv():
    return PlainTextResponse(hub.audit_csv(), media_type="text/csv",
                             headers={"content-disposition": 'attachment; filename="audit.csv"'})


@app.get("/api/audit/verify")
def audit_verify():
    with hub.lock:
        return verify(hub.audit)


@app.get("/api/audit/tamper-test")
def tamper():
    return hub.tamper_check()


TOOLS = [
    {"name": "list_my_tasks", "description": "Tasks routed to one person's agent.",
     "inputSchema": {"type": "object", "properties": {"person": {"type": "string"}}, "required": ["person"]}},
    {"name": "approve_task", "description": "Ask to approve a gated task. The hub applies the same rules as the screen.",
     "inputSchema": {"type": "object", "properties": {"person": {"type": "string"}, "task": {"type": "string"}},
                     "required": ["person", "task"]}},
]


@app.post("/mcp")
def mcp(message: dict):
    """A small JSON-RPC subset of MCP: initialize, tools/list, tools/call."""
    rid, method = message.get("id"), message.get("method")
    params = message.get("params") or {}
    if rid is None:
        return Response(status_code=202)
    reply = {"jsonrpc": "2.0", "id": rid}
    if method == "initialize":
        reply["result"] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "department-agent-hub", "version": "0.1.0"}}
    elif method == "tools/list":
        reply["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        args = params.get("arguments") or {}
        name = params.get("name")
        try:
            if name == "list_my_tasks":
                out = hub.inbox(str(args.get("person", "")))
            elif name == "approve_task":
                hub.decide(str(args.get("task", "")), str(args.get("person", "")), True)
                out = {"approved": args["task"]}
            else:
                return reply | {"error": {"code": -32602, "message": "Unknown tool"}}
            reply["result"] = {"content": [{"type": "text", "text": json.dumps(out)}], "structuredContent": out,
                               "isError": False}
        except Refused as exc:
            reply["result"] = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
    else:
        reply["error"] = {"code": -32601, "message": "Method not found"}
    return reply


app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
