"""Minimal MCP (JSON-RPC over HTTP). There is deliberately no tool that issues money."""
from __future__ import annotations

import json

from .core import compute_credit, redact, triage
from .data import ACCOUNTS, CATEGORIES

TOOLS = [
    {"name": "check_credit", "description": "What the credit policy allows for an account and problem type. Read only.",
     "inputSchema": {"type": "object", "properties": {"account": {"type": "string", "enum": list(ACCOUNTS)}, "category": {"type": "string", "enum": CATEGORIES}}, "required": ["account", "category"]}},
    {"name": "triage_ticket", "description": "Read a billing ticket and return a proposal for a person to approve. Issues nothing.",
     "inputSchema": {"type": "object", "properties": {"account": {"type": "string", "enum": list(ACCOUNTS)}, "text": {"type": "string"}}, "required": ["account", "text"]}},
]


def handle(msg: dict) -> dict:
    rid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}

    def ok(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def err(code: int, text: str) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "billing-credit-triage", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method != "tools/call":
        return err(-32601, "unknown method")
    try:
        args = params["arguments"]
        if params["name"] == "check_credit":
            amount, evidence = compute_credit(args["category"], ACCOUNTS[args["account"]])
            out = {"amount": amount, "evidence": evidence}
        elif params["name"] == "triage_ticket":
            out = triage(redact(str(args["text"])[:2000])[0], args["account"], use_model=False)
        else:
            return err(-32602, "unknown tool")
    except (KeyError, TypeError):
        return err(-32602, "bad arguments")
    return ok({"content": [{"type": "text", "text": json.dumps(out)}]})
