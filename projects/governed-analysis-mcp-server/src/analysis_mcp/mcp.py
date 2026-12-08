"""Model Context Protocol server: JSON-RPC 2.0 over HTTP POST (initialize, ping,
tools/list, tools/call). Tool results are text content with ``isError`` set on failure."""

import json

from analysis_mcp import __version__, tools
from analysis_mcp.auth import Principal
from analysis_mcp.service import Service

PROTOCOL = "2025-03-26"


def _err(mid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(svc: Service, principal: Principal | None, msg: object, via: str = "mcp") -> dict | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _err(None, -32600, "invalid request")
    mid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if "id" not in msg:
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "governed-analysis-mcp-server", "version": __version__}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if principal is None:
        svc.audit.append("anonymous", f"mcp:{method}", "denied", {"control": "authn"})
        return _err(mid, -32001, "unauthorized: bearer token required")
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": [
            {"name": n, "description": t["description"], "inputSchema": tools.schema(n)}
            for n, t in tools.TOOLS.items() if t["scope"] in principal.scopes]}}
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            return _err(mid, -32602, "tools/call needs a tool name and an arguments object")
        try:
            body, is_error = svc.call(principal, name, args, via), False
        except tools.ToolError as exc:
            body, is_error = {"error": str(exc), "control": exc.kind}, True
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "content": [{"type": "text", "text": json.dumps(body, default=str)}], "isError": is_error}}
    return _err(mid, -32601, f"method not found: {method}")


class InProcessClient:
    """What the analyst agent uses: the same JSON-RPC surface any external agent sees."""

    def __init__(self, svc: Service, principal: Principal):
        self.svc, self.principal, self.n = svc, principal, 0

    def call(self, tool: str, /, **args) -> tuple[dict, bool]:
        self.n += 1
        reply = handle(self.svc, self.principal, {
            "jsonrpc": "2.0", "id": self.n, "method": "tools/call",
            "params": {"name": tool, "arguments": args}}, via="agent")
        if "error" in reply:
            return {"error": reply["error"]["message"]}, True
        res = reply["result"]
        return json.loads(res["content"][0]["text"]), res["isError"]
