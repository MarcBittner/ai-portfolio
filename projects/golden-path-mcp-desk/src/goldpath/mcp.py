"""Model Context Protocol over streamable HTTP (stateless JSON responses): initialize, tools/list, tools/call."""

from __future__ import annotations

import json

from goldpath.metrics import scorecard
from goldpath.review import review
from goldpath.scaffold import EXPOSURES, STORES, TIERS, Spec, scaffold

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_DIFF = 40_000

TOOLS = [
    {"name": "scaffold_service", "description": "Create a new service repository on the golden path: Go service, ECS Fargate Terraform, CloudWatch alarm, CI with review gate.",
     "inputSchema": {"type": "object", "required": ["name"], "additionalProperties": False, "properties": {
         "name": {"type": "string"}, "team": {"type": "string"}, "exposure": {"enum": list(EXPOSURES)}, "store": {"enum": list(STORES)}, "tier": {"enum": list(TIERS)}}}},
    {"name": "review_change", "description": "Check a unified diff against platform guardrails. Returns block, warn or pass with file and line.",
     "inputSchema": {"type": "object", "required": ["diff"], "additionalProperties": False, "properties": {"diff": {"type": "string", "maxLength": MAX_DIFF}}}},
    {"name": "delivery_scorecard", "description": "DORA metrics, developer experience scores, golden path adoption and ranked platform investments.",
     "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}},
]


def call_tool(name: str, arguments: dict, platform_url: str) -> dict:
    if name == "scaffold_service":
        return scaffold(Spec(**{k: str(v) for k, v in arguments.items()}), platform_url)
    if name == "review_change":
        diff = arguments.get("diff")
        if not isinstance(diff, str) or len(diff) > MAX_DIFF:
            raise ValueError(f"diff must be a string of at most {MAX_DIFF} characters")
        return review(diff)
    if name == "delivery_scorecard":
        return scorecard()
    raise KeyError(name)


def handle(message: object, platform_url: str) -> dict | None:
    """One JSON-RPC message in, one response out, or None for a notification."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
    if "id" not in message:
        return None
    method, params, ident = message["method"], message.get("params") or {}, message["id"]

    def ok(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    def err(code: int, text: str) -> dict:
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": text}}

    if not isinstance(params, dict):
        return err(-32602, "params must be an object")
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return ok({"protocolVersion": wanted if wanted in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0], "capabilities": {"tools": {}},
                   "serverInfo": {"name": "golden-path", "version": "0.1.0"}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return err(-32602, "arguments must be an object")
        try:
            result = call_tool(str(params.get("name")), arguments, platform_url)
        except KeyError:
            return err(-32602, f"unknown tool: {params.get('name')}")
        except (TypeError, ValueError) as exc:
            return ok({"content": [{"type": "text", "text": str(exc)}], "isError": True})
        return ok({"content": [{"type": "text", "text": json.dumps(result)}], "structuredContent": result, "isError": False})
    return err(-32601, f"method not found: {method}")
