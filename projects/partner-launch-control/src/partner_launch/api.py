"""HTTP surface: the sandbox partner API, the MCP endpoint and the page's helpers."""

from __future__ import annotations

import json
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import agent, contract, evaluate, launch, platform
from .data import PARTNERS, SCHEMA

app = FastAPI(title="partner-launch-control", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000


class Workspace:
    def __init__(self) -> None:
        self.store = platform.Store()
        self.gate = agent.Gate(self.store)
        self.evidence: dict[str, dict] = {}
        self.change: dict | None = None
        self.versioned = False

    def ev(self, pid: str) -> dict:
        return self.evidence.setdefault(pid, {"requests": [], "owned": set()})


SPACES: OrderedDict[str, Workspace] = OrderedDict()


def space(request: Request) -> Workspace:
    key = request.headers.get("x-visitor-id", "public")[:64]
    ws = SPACES.pop(key, None) or Workspace()
    SPACES[key] = ws
    while len(SPACES) > 200:
        SPACES.popitem(last=False)
    return ws


def visitor(request: Request) -> str:
    return request.headers.get("x-visitor-id", "")[:64]


def partner(pid: str) -> dict:
    if pid not in PARTNERS:
        raise HTTPException(404, "unknown partner")
    return PARTNERS[pid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview() -> dict:
    keys = ("name", "key_id", "scopes", "version", "notes", "agent_token")
    return {"partners": {k: {f: v[f] for f in keys} for k, v in PARTNERS.items()},
            "schema": SCHEMA, "presets": contract.PRESETS}


class SignIn(BaseModel):
    partner: str
    body: str = Field(max_length=MAX_BODY)
    case: str = "valid"


@app.post("/api/sign")
def sign(req: SignIn) -> dict:
    """Test-mode helper: sign a request the way a partner would, optionally broken on purpose."""
    p = partner(req.partner)
    ts = int(time.time()) - (900 if req.case == "stale" else 0)
    secret = "sandbox-secret-rotated-away" if req.case == "wrong_secret" else p["secret"]
    body = req.body
    signature = platform.sign(secret, ts, "POST", "/v1/orders", body)
    if req.case == "tampered":
        body = body.replace('"TX"', '"DE"') if '"TX"' in body else body + " "
    return {"headers": {"X-Key-Id": p["key_id"], "X-Signature": signature,
                        "Idempotency-Key": f"idem-{ts}-{len(req.body)}"}, "body": body}


@app.post("/v1/orders")
async def create_order(request: Request) -> JSONResponse:
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "body too large")
    ws = space(request)
    headers = {k.lower(): v for k, v in request.headers.items()}
    status, out = ws.store.post_order(headers, raw.decode(errors="replace"))
    for pid, p in PARTNERS.items():
        if p["key_id"] == headers.get("x-key-id"):
            ws.ev(pid)["requests"].append(ws.store.requests[-1])
            del ws.ev(pid)["requests"][:-50]
    if len(ws.store.orders) > 200:
        ws.store.orders.pop(next(iter(ws.store.orders)))
    return JSONResponse(out, status_code=status)


class Hooks(BaseModel):
    partner: str
    mode: str = Field("slow", pattern="^(healthy|flaky|slow|stale_secret)$")
    dedupe: bool = False


@app.post("/api/webhooks")
def webhooks(req: Hooks, request: Request) -> dict:
    partner(req.partner)
    result = platform.deliver(req.mode, req.dedupe)
    space(request).ev(req.partner)["webhooks"] = result
    return result


class Change(BaseModel):
    preset: str = ""
    schema_text: str = Field("", max_length=MAX_BODY)
    versioned: bool = False


@app.post("/api/schema")
def schema(req: Change, request: Request) -> dict:
    try:
        if req.schema_text:
            new = json.loads(req.schema_text)
            for side in ("request", "response"):
                if not all("type" in f for f in new[side].values()):
                    raise ValueError("every field needs a type")
        else:
            new = contract.preset(req.preset)
        result = contract.assess(new)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise HTTPException(422, f"cannot read that schema: {e}") from None
    ws = space(request)
    ws.change, ws.versioned = result, req.versioned and result["breaking"] > 0
    return {**result, "versioned": ws.versioned, "proposed": new}


@app.post("/api/schema/notice")
def schema_notice(request: Request, llm: bool = True) -> dict:
    ws = space(request)
    if not ws.change or not ws.change["changes"]:
        raise HTTPException(409, "run a schema change first")
    return launch.notice(ws.change, llm, visitor(request))


class Ask(BaseModel):
    partner: str
    text: str = Field(max_length=600)
    llm: bool = True


@app.post("/api/agent")
def ask(req: Ask, request: Request) -> dict:
    partner(req.partner)
    gate = space(request).gate
    return agent.handle(gate, req.partner, req.text, req.llm, visitor(request))


class Decision(BaseModel):
    approval_id: str
    approve: bool


@app.post("/api/approve")
def approve(req: Decision, request: Request) -> dict:
    return space(request).gate.decide(req.approval_id, req.approve)


@app.get("/api/audit")
def audit(request: Request) -> dict:
    gate = space(request).gate
    return {"pending": list(gate.pending.values()), "log": gate.audit[-20:], "chain_ok": gate.chain_ok()}


@app.post("/mcp")
async def mcp(request: Request) -> Response:
    """Model Context Protocol over HTTP: initialize, tools/list, tools/call."""
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    pid = next((k for k, p in PARTNERS.items() if p["agent_token"] == token), None)
    if pid is None:
        raise HTTPException(401, "send Authorization: Bearer <agent token>")
    try:
        msg = json.loads(await request.body())
        method = msg["method"]
        params = msg.get("params") or {}
    except (ValueError, KeyError, TypeError, AttributeError):
        return JSONResponse({"jsonrpc": "2.0", "id": None,
                             "error": {"code": -32600, "message": "invalid request"}})
    if "id" not in msg:
        return Response(status_code=202)

    def reply(**body):
        return JSONResponse({"jsonrpc": "2.0", "id": msg["id"], **body})

    if method == "initialize":
        return reply(result={"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                             "serverInfo": {"name": "partner-launch-control", "version": "0.1.0"}})
    if method == "tools/list":
        return reply(result={"tools": agent.mcp_tool_list()})
    if method == "tools/call" and isinstance(params, dict):
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return reply(error={"code": -32602, "message": "arguments must be an object"})
        out = space(request).gate.call(pid, str(params.get("name")), args)
        return reply(result={"content": [{"type": "text", "text": json.dumps(out)}],
                             "isError": out["status"] == "refused"})
    return reply(error={"code": -32601, "message": "unknown method"})


class Notes(BaseModel):
    partner: str
    text: str = Field(max_length=2000)
    llm: bool = True


@app.post("/api/risks")
def risks(req: Notes, request: Request) -> dict:
    partner(req.partner)
    result = launch.read_notes(req.text, req.llm, visitor(request))
    ev = space(request).ev(req.partner)
    ev["risks"], ev["owned"] = result["risks"], set()
    return result


class Own(BaseModel):
    partner: str


@app.post("/api/risks/own")
def own(req: Own, request: Request) -> dict:
    partner(req.partner)
    ev = space(request).ev(req.partner)
    ev["owned"] = {r["quote"] for r in ev.get("risks") or []}
    return {"owned": len(ev["owned"])}


@app.post("/api/launch")
def decide_launch(request: Request, partner_id: str, llm: bool = True) -> dict:
    partner(partner_id)
    ws = space(request)
    ev = {**ws.ev(partner_id), "change": ws.change, "versioned": ws.versioned,
          "pending": list(ws.gate.pending.values())}
    return launch.memo(partner_id, launch.criteria(partner_id, ev), llm, visitor(request))


@app.get("/api/eval")
def eval_report() -> dict:
    report = evaluate.run()
    return {**report, "gate_ok": evaluate.gate(report)}
