import json
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .desk import Desk, Refused

app = FastAPI(title="Home health model pipeline audit")
desks: "OrderedDict[str, Desk]" = OrderedDict()
lock = threading.Lock()
MAX_VISITORS = 40


def desk_for(key: str) -> Desk:
    if key not in desks:
        desks[key] = Desk()
        while len(desks) > MAX_VISITORS:
            desks.popitem(last=False)
    desks.move_to_end(key)
    return desks[key]


def desk(response: Response, x_visitor: str = Header(default="shared", max_length=64)):
    response.headers["Cache-Control"] = "private, no-store"
    with lock:
        try:
            yield desk_for(x_visitor)
        except Refused as exc:
            raise HTTPException(409, str(exc)) from exc


Visitor = Annotated[Desk, Depends(desk)]


class Act(BaseModel):
    who: str = Field(default="", max_length=40)


class Decide(Act):
    column: str = Field(max_length=30)
    option: str = Field(max_length=30)


class Fix(Act):
    kind: str = Field(pattern="^(kg|status)$")
    value: str = Field(max_length=30)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/audit")
def audit(d: Visitor):
    return d.audit()


@app.get("/api/parity")
def parity(d: Visitor):
    return d.parity()


@app.get("/api/production")
def production(d: Visitor):
    return d.production()


@app.post("/api/decide")
def decide(body: Decide, d: Visitor):
    d.decide(body.column, body.option, body.who)
    return d.parity()


@app.post("/api/retire")
def retire(d: Visitor):
    d.retire()
    return d.parity()


@app.post("/api/release")
def release(body: Act, d: Visitor):
    d.release(body.who)
    return d.production()


@app.post("/api/batch")
def batch(d: Visitor):
    d.next_batch()
    return d.production()


@app.post("/api/fix")
def fix(body: Fix, d: Visitor):
    d.fix(body.kind, body.value, body.who)
    return d.production()


@app.post("/api/reset")
def reset(x_visitor: str = Header(default="shared", max_length=64)):
    with lock:
        desks.pop(x_visitor, None)
    return {"status": "reset"}


@app.get("/api/runbook")
def runbook(d: Visitor):
    return PlainTextResponse(d.runbook(), headers={"Cache-Control": "private, no-store",
                                                   "Content-Disposition": 'attachment; filename="runbook.md"'})


TOOLS = {
    "audit_pipelines": ("Findings from running the legacy pipelines side by side.", lambda d: d.audit()["findings"]),
    "production_status": ("Batches, failed data checks and deployed version.", lambda d: d.production()),
    "read_runbook": ("The runbook for the consolidated pipeline.", lambda d: d.runbook()),
}


@app.post("/mcp")
def mcp(body: dict, x_visitor: str = Header(default="shared", max_length=64)):
    """Read-only Model Context Protocol tools over streamable HTTP, JSON responses only."""
    method, rid = body.get("method"), body.get("id")
    if rid is None:
        return Response(status_code=202)
    ok = {"jsonrpc": "2.0", "id": rid}
    if method == "initialize":
        return ok | {"result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                                "serverInfo": {"name": "care-model-pipeline-audit", "version": "0.1.0"}}}
    if method == "tools/list":
        return ok | {"result": {"tools": [{"name": n, "description": t, "inputSchema": {"type": "object"}} for n, (t, _) in TOOLS.items()]}}
    name = (body.get("params") or {}).get("name")
    if method == "tools/call" and name in TOOLS:
        with lock:
            out = TOOLS[name][1](desk_for(x_visitor))
        return ok | {"result": {"content": [{"type": "text", "text": out if isinstance(out, str) else json.dumps(out)}]}}
    return ok | {"error": {"code": -32601, "message": "unknown method or tool"}}
