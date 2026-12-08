"""Minimal MCP server: JSON-RPC 2.0 with initialize, tools/list and tools/call."""

import json
from collections.abc import Callable
from dataclasses import dataclass

PROTOCOL = "2024-11-05"


@dataclass
class Tool:
    name: str
    description: str
    schema: dict
    fn: Callable[[dict], dict]
    write: bool = False


class McpServer:
    def __init__(self, name: str, tools: list[Tool]):
        self.name = name
        self.tools = {t.name: t for t in tools}

    def handle(self, req: dict) -> dict:
        rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
        if method == "initialize":
            return _ok(
                rid,
                {
                    "protocolVersion": PROTOCOL,
                    "serverInfo": {"name": self.name},
                    "capabilities": {"tools": {}},
                },
            )
        if method == "tools/list":
            return _ok(
                rid,
                {
                    "tools": [
                        {
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": t.schema,
                            "annotations": {"readOnlyHint": not t.write},
                        }
                        for t in self.tools.values()
                    ]
                },
            )
        if method == "tools/call":
            tool = self.tools.get(params.get("name", ""))
            if tool is None:
                return _err(rid, -32602, f"unknown tool {params.get('name')!r}")
            try:
                out = tool.fn(params.get("arguments") or {})
            except ToolError as e:
                return _ok(
                    rid,
                    {
                        "isError": True,
                        "content": [{"type": "text", "text": json.dumps({"error": str(e)})}],
                    },
                )
            return _ok(
                rid, {"isError": False, "content": [{"type": "text", "text": json.dumps(out)}]}
            )
        return _err(rid, -32601, f"method not found: {method}")


class ToolError(Exception):
    pass


def _ok(rid, result):
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def _err(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}
