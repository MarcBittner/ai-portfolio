"""Minimal MCP-style JSON-RPC surface: every tool call goes through the same access check."""
from __future__ import annotations

from .platform import Platform

TOOL = {
    "name": "read_context",
    "description": "Read one shared-context entry as a registered agent.",
    "inputSchema": {
        "type": "object",
        "properties": {"agent": {"type": "string"}, "key": {"type": "string"}, "school": {"type": "string"}},
        "required": ["agent", "key"],
    },
}


def handle(p: Platform, req: dict) -> dict:
    rid, method = req.get("id"), req.get("method")

    def ok(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def err(code: int, message: str) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    if method == "tools/list":
        return ok({"tools": [TOOL]})
    if method != "tools/call":
        return err(-32601, "method not found")
    params = req.get("params")
    if not isinstance(params, dict) or params.get("name") != TOOL["name"]:
        return err(-32602, "unknown tool")
    args = params.get("arguments")
    if not isinstance(args, dict):
        return err(-32602, "arguments required")
    agent, key, school = args.get("agent"), args.get("key"), args.get("school")
    if not isinstance(agent, str) or agent not in p.agents or not isinstance(key, str):
        return err(-32602, "unregistered agent or missing key")
    d = p.read(agent, key[:80], school if isinstance(school, str) else None)
    text = p.context[key]["text"] if d["allowed"] else f"denied by {d['rule']}: {d['reason']}"
    return ok({"content": [{"type": "text", "text": text}], "isError": not d["allowed"]})
