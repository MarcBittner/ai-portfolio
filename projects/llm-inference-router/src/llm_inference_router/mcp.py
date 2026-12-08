"""Minimal MCP server (JSON-RPC 2.0 over HTTP POST) exposing routing data to agents."""

from __future__ import annotations

import json

PROTOCOL = "2025-03-26"

TOOLS = [
    {
        "name": "get_routing_stats",
        "description": "Totals: requests, cache hits, fallbacks, blocks, cost, savings.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_providers",
        "description": "Providers with measured quality per task, and breaker state.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "explain_decision",
        "description": "Ranking, attempts and replay result for one logged decision.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]},
    },
    {
        "name": "route_preview",
        "description": "Rank providers for a prompt without executing it.",
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string"}, "objective": {"type": "string"}},
            "required": ["prompt"],
        },
    },
]


def _text(obj: object, error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(obj, indent=2)}], "isError": error}


def call_tool(engine, name: str, args: dict) -> dict:
    if name == "get_routing_stats":
        return _text(engine.stats())
    if name == "list_providers":
        return _text({"quality": engine.bench["quality"], "state": engine.stats()["providers"]})
    if name == "explain_decision":
        did = args.get("id")
        rec = next((r for r in engine.log if r["id"] == did), None)
        if rec is None:
            return _text({"error": f"no decision {did}"}, True)
        return _text({"decision": {k: v for k, v in rec.items() if k != "snapshot"}, "replay": engine.replay(did)})
    if name == "route_preview":
        try:
            return _text(engine.preview(args.get("prompt", ""), args.get("objective", "balanced")))
        except KeyError:
            return _text({"error": "unknown objective"}, True)
    return _text({"error": f"unknown tool {name}"}, True)


def handle(engine, msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method", "")
    if mid is None:
        return None
    if method == "initialize":
        res = {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "llm-inference-router", "version": "0.1.0"},
        }
    elif method == "tools/list":
        res = {"tools": TOOLS}
    elif method == "tools/call":
        p = msg.get("params", {})
        res = call_tool(engine, p.get("name", ""), p.get("arguments") or {})
    elif method == "ping":
        res = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}
