import json
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import mdm, policy
from .data import GROUPS, PEOPLE
from .store import QA_APPROVERS, Refused, Workspace

MAX_SESSIONS = 500
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Clinical master data and MCP access desk")
sessions: OrderedDict[str, Workspace] = OrderedDict()


def workspace(sid: str) -> Workspace:
    if sid not in sessions:
        sessions[sid] = Workspace()
        while len(sessions) > MAX_SESSIONS:
            sessions.popitem(last=False)
    sessions.move_to_end(sid)
    return sessions[sid]


class Change(BaseModel):
    change: str


class Release(Change):
    approver: str


class Merge(BaseModel):
    key: str


def known(change_id: str) -> str:
    if change_id not in policy.CHANGES:
        raise HTTPException(404, "Unknown change")
    return change_id


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_demo_session: str = Header("shared", max_length=64)) -> dict:
    ws = workspace(x_demo_session)
    return {
        "groups": [g | {"golden": g["key"] in ws.golden} for g in mdm.match()],
        "people": {k: {"name": n, "group": GROUPS[g]} for k, (n, g) in PEOPLE.items()},
        "tools": policy.TOOLS,
        "access": {GROUPS[g]: t for g, t in ws.live.items()},
        "changes": {
            k: {"title": c["title"], "why": c["why"], "gxp": policy.is_gxp(k), "terraform": policy.terraform(k),
                "run": ws.tested.get(k), "released": any(r["change"] == k for r in ws.released)}
            for k, c in policy.CHANGES.items()
        },
        "approvers": list(QA_APPROVERS),
        "audit": ws.audit,
    }


@app.post("/api/reset")
def reset(x_demo_session: str = Header("shared", max_length=64)) -> dict:
    sessions.pop(x_demo_session, None)
    return {"reset": True}


@app.post("/api/merge")
def merge(body: Merge, x_demo_session: str = Header("shared", max_length=64)) -> dict:
    workspace(x_demo_session).approve_merge(body.key)
    return {"approved": body.key}


@app.post("/api/test-change")
def test_change(body: Change, x_demo_session: str = Header("shared", max_length=64)) -> dict:
    return workspace(x_demo_session).test_change(known(body.change))


@app.post("/api/release")
def release(body: Release, x_demo_session: str = Header("shared", max_length=64)) -> dict:
    return workspace(x_demo_session).release(known(body.change), body.approver)


@app.get("/api/evidence/{change_id}")
def evidence(change_id: str, session: str = "shared") -> Response:
    ws = workspace(session[:64])
    record = next((r for r in ws.released if r["change"] == change_id), None)
    if record is None:
        raise HTTPException(404, "Not released")
    pack = record | {"audit_trail": ws.audit}
    return Response(json.dumps(pack, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="evidence-{secrets.token_hex(3)}.json"'})


def rpc_error(rid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


@app.post("/mcp")
async def mcp(request: Request, authorization: str = Header(""), x_demo_session: str = Header("shared", max_length=64)):
    """MCP over HTTP (JSON responses only). The bearer token stands in for a directory sign-in."""
    try:
        msg = await request.json()
        method, rid = msg["method"], msg.get("id")
    except (ValueError, KeyError, TypeError, AttributeError):
        return JSONResponse(rpc_error(None, -32700, "Parse error"), status_code=400)
    person = authorization.removeprefix("Bearer ").removeprefix("demo-")
    if person not in PEOPLE:
        return JSONResponse(rpc_error(rid, -32001, "Send Authorization: Bearer demo-clin, demo-fin or demo-help"), status_code=401)
    if rid is None:
        return Response(status_code=202)
    ws = workspace(x_demo_session)
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "clinical-master-data", "version": "0.1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        allowed = ws.live[PEOPLE[person][1]]
        result = {"tools": [{"name": n, "description": t["description"], "inputSchema": {"type": "object", "properties": {}}}
                            for n, t in policy.TOOLS.items() if n in allowed]}
    elif method == "tools/call":
        try:
            data = ws.call_tool(person, str(params.get("name")))
            result = {"content": [{"type": "text", "text": json.dumps(data)}], "structuredContent": data, "isError": False}
        except Refused as exc:
            result = {"content": [{"type": "text", "text": f"Refused: {exc}"}], "isError": True}
    else:
        return rpc_error(rid, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": rid, "result": result}
