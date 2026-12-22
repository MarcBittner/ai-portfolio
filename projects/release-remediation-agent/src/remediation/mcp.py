"""A small Model Context Protocol server (JSON-RPC: initialize, tools/list, tools/call) and the client the agent uses to call it."""
from __future__ import annotations

import json
from collections.abc import Callable

from langchain_core.tools import BaseTool, StructuredTool, tool

from .data import FINDINGS, PACKAGES

PROTOCOL = "2025-06-18"


@tool
def get_finding(finding_id: str) -> dict:
    """Read one scan finding from the release scanner."""
    f = FINDINGS[finding_id]
    return {k: f[k] for k in ("release", "severity", "title", "detail", "package")} | {"id": finding_id}


@tool
def get_fixed_version(package: str) -> dict:
    """Look up the installed and fixed versions of a package in the advisory service."""
    return PACKAGES.get(package, {"installed": None, "fixed": None})


TOOLS: dict[str, BaseTool] = {t.name: t for t in (get_finding, get_fixed_version)}


def handle(message: dict) -> dict | None:
    method, mid = message.get("method"), message.get("id")
    if mid is None:
        return None

    def ok(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code: int, text: str) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": PROTOCOL, "capabilities": {"tools": {}}, "serverInfo": {"name": "release-tools", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": [{"name": t.name, "description": t.description, "inputSchema": t.args_schema.model_json_schema()} for t in TOOLS.values()]})
    if method == "tools/call":
        params = message.get("params") or {}
        t = TOOLS.get(params.get("name"))
        if t is None:
            return err(-32602, "unknown tool")
        try:
            result = t.invoke(params.get("arguments") or {})
        except (KeyError, ValueError) as e:
            return ok({"isError": True, "content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}]})
        return ok({"isError": False, "content": [{"type": "text", "text": json.dumps(result)}], "structuredContent": result})
    return err(-32601, "method not found")


class Client:
    """Speaks the protocol to any transport; the app passes the in-process server."""

    def __init__(self, send: Callable[[dict], dict | None] = handle):
        self.send, self.n = send, 0
        self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "agent", "version": "0.1.0"}})

    def request(self, method: str, params: dict) -> dict:
        self.n += 1
        reply = self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        if "error" in reply:
            raise RuntimeError(reply["error"]["message"])
        return reply["result"]

    def tools(self) -> list[StructuredTool]:
        """The server's tools as LangChain tools."""

        def bind(name: str):
            def call(**kwargs) -> dict:
                r = self.request("tools/call", {"name": name, "arguments": kwargs})
                if r["isError"]:
                    raise ValueError(r["content"][0]["text"])
                return r["structuredContent"]

            return call

        return [StructuredTool.from_function(bind(t["name"]), name=t["name"], description=t["description"], args_schema=t["inputSchema"])
                for t in self.request("tools/list", {})["tools"]]
