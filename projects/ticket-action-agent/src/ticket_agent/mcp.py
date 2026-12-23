"""A small MCP server: JSON-RPC 2.0 over HTTP with initialize, ping, tools/list and tools/call."""

import json

from ticket_agent.tools import TOOLS, ToolError
from ticket_agent.world import World

PROTOCOL = "2025-06-18"


def _result(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def handle(world: World, claims: dict, request: dict) -> dict | None:
    rid, method, params = request.get("id"), request.get("method"), request.get("params") or {}
    if rid is None:
        return None
    if not isinstance(params, dict):
        return _error(rid, -32602, "params must be an object")
    if method == "initialize":
        return _result(rid, {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                             "serverInfo": {"name": "ticket-action-tools", "version": "0.1.0"}})
    if method == "ping":
        return _result(rid, {})
    allowed = {n: t for n, t in TOOLS.items() if t.scope in claims["scope"]}
    if method == "tools/list":
        return _result(rid, {"tools": [t.schema() for t in allowed.values()]})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or name not in TOOLS:
            return _error(rid, -32602, f"unknown tool {name!r}")
        tool = TOOLS[name]
        try:
            if name not in allowed:
                raise ToolError(f"missing scope {tool.scope}")
            if not isinstance(args, dict) or set(args) != set(tool.params) or not all(isinstance(v, str) for v in args.values()):
                raise ToolError(f"arguments must be exactly {list(tool.params)}, all strings")
            out = tool.run(world, claims, **args)
        except ToolError as exc:
            return _result(rid, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
        return _result(rid, {"content": [{"type": "text", "text": json.dumps(out)}], "structuredContent": {"result": out},
                             "isError": False})
    return _error(rid, -32601, f"unknown method {method!r}")
