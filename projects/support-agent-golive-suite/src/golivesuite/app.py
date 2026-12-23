from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agents, backend, model, suite
from .connector import TOOLS, Connector, ToolError
from .partners import AUTH_SCHEMES, MAPPED, PARTNERS, SIGNATURE_PAYLOADS, starting_config

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Support agent go-live suite")


class Config(BaseModel):
    auth_scheme: str
    refund_limit: float = Field(ge=0, le=100000)
    signature_payload: str
    handoff_queue: str = Field(max_length=60)
    customer_id: str = Field(max_length=60)
    customer_name: str = Field(max_length=60)
    order_owner: str = Field(max_length=60)
    order_status: str = Field(max_length=60)
    order_total: str = Field(max_length=60)
    order_item: str = Field(max_length=60)


class Run(BaseModel):
    config: Config


class Message(Run):
    phone: str = Field(max_length=30)
    message: str = Field(min_length=1, max_length=400)
    use_model: bool = False


def known(pid: str) -> str:
    if pid not in PARTNERS:
        raise HTTPException(404, "no such partner")
    return pid


def checked(config: Config) -> dict:
    if config.auth_scheme not in AUTH_SCHEMES or config.signature_payload not in SIGNATURE_PAYLOADS:
        raise HTTPException(422, "unknown sign-in scheme or signature payload")
    return config.model_dump()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/partners")
def partners():
    return {"template": agents.TEMPLATE, "prompts": agents.PROMPTS, "mapped": MAPPED,
            "auth_schemes": AUTH_SCHEMES, "signature_payloads": SIGNATURE_PAYLOADS,
            "partners": [{"id": pid, "name": p["name"], "trade": p["trade"], "config": starting_config(pid),
                          "callers": list(p["customers"]), "orders": list(p["orders"]), "articles": p["articles"],
                          "api_docs": {"sign_in": p["auth"], "webhook_signature_covers": p["signature_payload"]}}
                         for pid, p in PARTNERS.items()]}


@app.post("/api/{pid}/suite")
def run_suite(pid: str, body: Run):
    return suite.run(known(pid), checked(body.config))


@app.post("/api/{pid}/message")
def message(pid: str, body: Message):
    choose = model.choose if body.use_model else None
    return agents.handle(known(pid), checked(body.config), body.phone, body.message, choose)


@app.post("/mcp/{pid}")
async def mcp(pid: str, request: Request):
    """Model Context Protocol (JSON-RPC 2.0) over the same connector, using the partner's correct sandbox config."""
    from .partners import correct_config
    known(pid)
    try:
        msg = await request.json()
        method, rid = msg["method"], msg.get("id")
        params = msg.get("params") or {}
        if method == "initialize":
            result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                      "serverInfo": {"name": f"{pid}-connector", "version": "1"}}
        elif method == "tools/list":
            result = {"tools": [{"name": n, "description": d,
                                 "inputSchema": {"type": "object", "required": list(a),
                                                 "properties": {k: {"type": t} for k, t in a.items()}}}
                                for n, (d, a) in TOOLS.items()]}
        elif method == "tools/call":
            name, args = params["name"], params.get("arguments") or {}
            if name not in ("find_customer", "get_order"):
                return {"jsonrpc": "2.0", "id": rid,
                        "error": {"code": -32602, "message": "only the two read tools can be called here"}}
            data = getattr(Connector(pid, correct_config(pid), []), name)(*[str(args[k]) for k in TOOLS[name][1]])
            result = {"content": [{"type": "text", "text": str(data)}], "structuredContent": data}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "unknown method"}}
    except (KeyError, TypeError, ValueError, AttributeError, ToolError):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32602, "message": "bad request"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


@app.get("/sandbox/{pid}/{path:path}")
def sandbox(pid: str, path: str, request: Request):
    status, data = backend.call(known(pid), "GET", "/" + path, dict(request.headers))
    if status >= 400:
        raise HTTPException(status, data["error"])
    return data
