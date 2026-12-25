"""The same tools over the Model Context Protocol (JSON-RPC over HTTP)."""
from __future__ import annotations

import json

from . import metrics
from .data import clients
from .reason import answer

CLIENT = {"type": "string", "enum": [c["id"] for c in clients()]}
TOOLS = [
    {"name": "get_figure", "description": "One approved figure for a client, with the source rows behind it.",
     "inputSchema": {"type": "object", "required": ["client", "metric"], "properties": {
         "client": CLIENT, "metric": {"type": "string", "enum": [k for k, _ in metrics.DEFINITIONS]},
         "period": {"type": "string", "enum": ["last", "prior"]}}}},
    {"name": "ask", "description": "Ask a question about a client. Returns cited figures, or says it does not know.",
     "inputSchema": {"type": "object", "required": ["client", "question"],
                     "properties": {"client": CLIENT, "question": {"type": "string", "maxLength": 300}}}},
]


def call(name: str, args: dict) -> dict:
    client = args.get("client")
    if client not in CLIENT["enum"]:
        raise ValueError("unknown client")
    if name == "get_figure":
        if args.get("metric") not in dict(metrics.DEFINITIONS):
            raise ValueError("unknown metric")
        return metrics.compute(args["metric"], client, "prior" if args.get("period") == "prior" else "last").public()
    if name == "ask":
        got = answer(str(args.get("question", ""))[:300], client)
        return {k: got[k] for k in ("status", "answer", "warnings", "plan")}
    raise ValueError("unknown tool")


def handle(message: dict) -> dict | None:
    ident, method, params = message.get("id"), message.get("method"), message.get("params") or {}
    if ident is None:
        return None
    reply = {"jsonrpc": "2.0", "id": ident}
    if method == "initialize":
        return {**reply, "result": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                                    "serverInfo": {"name": "client-books", "version": "0.1.0"}}}
    if method == "ping":
        return {**reply, "result": {}}
    if method == "tools/list":
        return {**reply, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            out = call(params.get("name", ""), params.get("arguments") or {})
        except (ValueError, TypeError, AttributeError) as ex:
            return {**reply, "result": {"content": [{"type": "text", "text": str(ex)}], "isError": True}}
        return {**reply, "result": {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}}
    return {**reply, "error": {"code": -32601, "message": "method not found"}}
