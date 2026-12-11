"""Read-only release tools, served as an MCP server (JSON-RPC 2.0 over HTTP) and used by the agent.

There is deliberately no approve or deploy tool: an agent can investigate, a person promotes.
"""

from __future__ import annotations

import json

from .pipeline import run
from .releases import RELEASES


def _stage(rid: str, name: str) -> dict:
    return next((s for s in run(rid)["stages"] if s["name"] == name), {"name": name, "skipped": "an earlier gate stopped the pipeline"})


TOOLS = {
    "get_diff": ("What changed in this release", lambda r: {"title": RELEASES[r]["title"], "author": RELEASES[r]["author"], "diff": RELEASES[r]["diff"]}),
    "get_iam_scan": ("IAM and network findings from the Terraform plan", lambda r: _stage(r, "iam-scan")),
    "get_eval": ("Per-field extraction accuracy and recall against the baseline", lambda r: _stage(r, "eval")),
    "get_canary": ("Error rate and latency at each traffic step", lambda r: _stage(r, "canary")),
}
SCHEMA = {"type": "object", "properties": {"release": {"type": "string", "enum": list(RELEASES)}}, "required": ["release"]}


def call(name: str, release: str) -> dict:
    return TOOLS[name][1](release)


def handle(msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    def err(code, message):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}
    params = msg.get("params") or {}
    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "truck-injury-claim-model-gate", "version": "0.1.0"}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": SCHEMA, "annotations": {"readOnlyHint": True}} for n, (d, _) in TOOLS.items()]})
    if method == "tools/call":
        name, release = params.get("name"), (params.get("arguments") or {}).get("release")
        if name not in TOOLS or release not in RELEASES:
            return err(-32602, "unknown tool or release")
        return ok({"content": [{"type": "text", "text": json.dumps(call(name, release))}], "isError": False})
    return err(-32601, "method not found")
