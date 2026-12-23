import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, data, evals, tools

app = FastAPI(title="footfall-answers")
db = data.build()


class Question(BaseModel):
    workspace: str = "coffee"
    question: str = Field(min_length=3, max_length=300)
    fail_once: bool = False


class Settings(BaseModel):
    number_check: bool = True
    note_filter: bool = True
    privacy: bool = True


class Rpc(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = None
    method: str
    params: dict = Field(default_factory=dict)


def workspace(ws: str) -> str:
    if ws not in data.WORKSPACES:
        raise HTTPException(404, "unknown workspace")
    return ws


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/overview")
def overview(ws: str = "coffee"):
    workspace(ws)
    return {"workspaces": [{"id": k, "name": v[0]} for k, v in data.WORKSPACES.items()],
            **tools.visit_change(db, ws)}


@app.post("/api/ask")
def ask(body: Question, request: Request):
    ws = workspace(body.workspace)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client.host if request.client else "")
    events = agent.run(db, ws, body.question, visitor=visitor, fail_once=body.fail_once)
    return StreamingResponse((f"data: {json.dumps(e)}\n\n" for e in events), media_type="text/event-stream",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


@app.post("/api/evals")
def run_evals(settings: Settings):
    return evals.run_all(db, **settings.model_dump())


@app.post("/mcp")
def mcp(rpc: Rpc, request: Request):
    """Model Context Protocol (JSON-RPC over HTTP): the same scoped tools, for outside agents."""
    ws = workspace(request.headers.get("x-workspace", "coffee"))
    reply: dict = {"jsonrpc": "2.0", "id": rpc.id}
    if rpc.method == "initialize":
        reply["result"] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "footfall-answers", "version": "0.1.0"}}
    elif rpc.method == "tools/list":
        reply["result"] = {"tools": [
            {"name": k, "description": d, "inputSchema": {"type": "object", "additionalProperties": False,
             "properties": {n: {"type": t, **({"items": {"type": "string"}} if t == "array" else {})}
                            for n, t in p.items()}}}
            for k, (_, d, p) in tools.TOOLS.items()]}
    elif rpc.method == "tools/call":
        try:
            out = tools.call(db, ws, rpc.params.get("name"), rpc.params.get("arguments") or {})
            reply["result"] = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
        except tools.ToolError as e:
            reply["result"] = {"content": [{"type": "text", "text": str(e)}], "isError": True}
    else:
        reply["error"] = {"code": -32601, "message": "method not found"}
    return reply


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
