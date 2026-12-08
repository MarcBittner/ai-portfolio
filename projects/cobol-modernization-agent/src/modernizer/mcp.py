"""Model Context Protocol tools over stateless streamable HTTP (JSON responses only)."""

from __future__ import annotations

import json

from . import cobol, gate
from .programs import PROGRAMS

_PROGRAM = {"type": "string", "enum": list(PROGRAMS)}


def _schema(**props):
    return {"type": "object", "properties": props, "required": list(props)}


TOOLS = [
    {"name": "extract_rules", "description": "Business rules of a legacy program, with source line numbers.",
     "inputSchema": _schema(program=_PROGRAM)},
    {"name": "run_legacy", "description": "Run the legacy program on one input set.",
     "inputSchema": _schema(program=_PROGRAM, inputs={"type": "object"})},
    {"name": "review_python", "description": "Static checks and parity of a Python rewrite against the legacy program.",
     "inputSchema": _schema(program=_PROGRAM, source={"type": "string"})},
]


def _call(name: str, args: dict):
    program = PROGRAMS[args["program"]]
    if name == "extract_rules":
        return cobol.rules(program)
    if name == "run_legacy":
        value, lines = cobol.run(program, args["inputs"])
        return {program["output"]: str(value), "lines_run": lines}
    if name == "review_python":
        return gate.review(str(args["source"]), program)
    raise KeyError(name)


def handle(msg: dict) -> dict | None:
    method, ident = msg.get("method"), msg.get("id")
    if ident is None:
        return None

    def reply(result):
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    if method == "initialize":
        return reply({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "cobol-modernization-agent", "version": "0.1.0"}})
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        try:
            result = _call(params.get("name", ""), params.get("arguments") or {})
        except Exception as exc:  # tool errors go back to the calling model
            return reply({"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True})
        return reply({"content": [{"type": "text", "text": json.dumps(result)}], "isError": False})
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "method not found"}}
