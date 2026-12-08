"""A minimal MCP server (JSON-RPC 2.0 over HTTP POST) exposing the read-only checks.

Only tools that cannot change anything are listed. The mutating path is the approval ledger and has no MCP tool."""

from __future__ import annotations

import json

from . import controls, tools
from .fixtures import SOURCES, Incident, build

PROTOCOL = "2025-03-26"
INCIDENT = {"incident": {"type": "string", "description": "incident id such as sg_ingress-0"}}


def _tools() -> list[dict]:
    spec = [(n, f(build("healthy", 0)).hypothesis) for n, f in tools.CHECKS.items()]
    out = [{"name": n, "description": f"Read-only. Tests: {h}.", "inputSchema": {"type": "object", "properties": INCIDENT, "required": ["incident"]}}
           for n, h in spec]
    out.append({"name": "get_evidence", "description": "Read-only. Raw evidence text for one source: " + ", ".join(SOURCES) + ".",
                "inputSchema": {"type": "object", "properties": {**INCIDENT, "source": {"type": "string"}}, "required": ["incident", "source"]}})
    out.append({"name": "lookup_control", "description": "Read-only. SOC 2 criterion text for an id such as CC6.6.",
                "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}})
    return out


def _incident(iid: str) -> Incident:
    kind, _, seed = iid.partition("-")
    if not seed.isdigit():
        raise ValueError("incident id must look like sg_ingress-0")
    return build(kind, int(seed))


def call(name: str, args: dict) -> dict:
    if name in tools.CHECKS:
        r = tools.CHECKS[name](_incident(args["incident"]))
        return {"supported": r.supported, "summary": r.summary, "facts": r.facts, "evidence": r.refs}
    if name == "get_evidence":
        inc = _incident(args["incident"])
        if args["source"] not in SOURCES:
            raise ValueError("unknown source")
        return {"source": args["source"], "text": inc.sources[args["source"]]}
    if name == "lookup_control":
        c = controls.lookup(args["id"])
        if not c:
            raise ValueError("unknown control")
        return c
    raise ValueError("unknown tool")


def handle(req: dict) -> dict | None:
    rid, method = req.get("id"), req.get("method", "")
    if rid is None:
        return None
    try:
        if method == "initialize":
            res = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}}, "serverInfo": {"name": "aws-connection-triage", "version": "0.1.0"}}
        elif method == "tools/list":
            res = {"tools": _tools()}
        elif method == "tools/call":
            p = req.get("params", {})
            res = {"content": [{"type": "text", "text": json.dumps(call(p.get("name", ""), p.get("arguments", {})))}], "isError": False}
        elif method == "ping":
            res = {}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    except (ValueError, KeyError) as e:
        if method == "tools/call":
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}}
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": str(e)}}
    return {"jsonrpc": "2.0", "id": rid, "result": res}
