"""Minimal MCP server over HTTP (JSON-RPC 2.0, stateless): the same alert store the web page reads, exposed as tools."""

from __future__ import annotations

import json

from . import pipeline, store

TOOLS = [
    {"name": "search_alerts", "description": "List alerts, newest first. Optional filters: min_severity, ticker, event, limit.",
     "inputSchema": {"type": "object", "properties": {"min_severity": {"type": "string", "enum": pipeline.SEVERITY},
                                                      "ticker": {"type": "string"}, "event": {"type": "string", "enum": pipeline.EVENTS},
                                                      "limit": {"type": "integer"}}}},
    {"name": "get_item", "description": "One item with its resolved entity, verified extractions and resolution trace.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}},
    {"name": "resolve_entity", "description": "Resolve a text to a company as of a date (point-in-time aliases); abstains when ambiguous.",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}, "date": {"type": "string"}}, "required": ["text", "date"]}},
]


def call_tool(name: str, args: dict) -> dict:
    if name == "search_alerts":
        return {"alerts": store.search(args.get("min_severity", "low"), args.get("ticker", ""), args.get("event", ""),
                                       int(args.get("limit", 10)))}
    if name == "get_item":
        rec = store.get(str(args.get("id", "")))
        if not rec:
            raise KeyError("unknown item id")
        return store.detail(rec)
    if name == "resolve_entity":
        r = pipeline.resolve(str(args.get("text", ""))[:4000], str(args.get("date", ""))[:10])
        return {"status": r["status"], "entity": r["entity"], "candidates": r["candidates"], "flags": r["flags"], "trace": r["trace"]}
    raise KeyError("unknown tool")


def handle(msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method", "")
    if mid is None:
        return None
    if method == "initialize":
        return _ok(mid, {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                         "serverInfo": {"name": "biotech-filing-alert-desk", "version": "0.1.0"}})
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": TOOLS})
    if method == "tools/call":
        p = msg.get("params") or {}
        try:
            out = call_tool(p.get("name", ""), p.get("arguments") or {})
            return _ok(mid, {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False})
        except (KeyError, ValueError) as exc:
            return _ok(mid, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}


def _ok(mid, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "result": result}
