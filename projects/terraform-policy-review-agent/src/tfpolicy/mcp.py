"""Minimal MCP (JSON-RPC 2.0) tool surface. Read-only: approval stays with a human."""

from __future__ import annotations

import json

from .compose import find_duplicates
from .plan import Plan, PlanError
from .policies import build_fix, evaluate, policy_catalog

TOOLS = [
    {"name": "review_plan", "description": "Evaluate a terraform show -json plan against the "
     "policy rules; returns findings with blast radius.",
     "inputSchema": {"type": "object", "properties": {"plan": {"type": "object"}},
                     "required": ["plan"]}},
    {"name": "list_policies", "description": "List the policy-as-code rules.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def _review(args: dict) -> dict:
    plan = Plan.parse(args.get("plan"))
    out = []
    for f in evaluate(plan):
        fix = build_fix(plan, f)
        out.append({**f.as_dict(), "diff": fix["diff"], "blast": fix["blast"]})
    return {"findings": out, "refactors": [d["id"] for d in find_duplicates(plan)]}


def handle(msg: dict) -> dict | None:
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "terraform-policy-review", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        name, args = params.get("name"), params.get("arguments") or {}
        try:
            if name == "review_plan":
                result = _review(args)
            elif name == "list_policies":
                result = {"policies": policy_catalog()}
            else:
                return err(-32602, f"unknown tool {name}")
        except PlanError as exc:
            return ok({"isError": True, "content": [{"type": "text", "text": str(exc)}]})
        return ok({"content": [{"type": "text", "text": json.dumps(result)}]})
    return err(-32601, "method not found")
