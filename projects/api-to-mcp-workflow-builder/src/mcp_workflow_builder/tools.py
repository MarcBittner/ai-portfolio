"""OpenAPI document -> MCP tool definitions, plus the gaps the spec itself shows."""
from __future__ import annotations

from typing import Any

from .data import SCOPES


def _schema(op: dict[str, Any]) -> dict[str, Any]:
    props: dict[str, Any] = {}
    required: list[str] = []
    for p in op.get("parameters", []):
        props[p["name"]] = {**p.get("schema", {}), "description": f"{p['in']} parameter"}
        if p.get("required"):
            required.append(p["name"])
    body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    if body:
        props.update(body.get("properties", {}))
        required += body.get("required", [])
    return {"type": "object", "properties": props, "required": sorted(set(required)),
            "additionalProperties": False}


def tools_from_spec(spec: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            name = op["operationId"]
            out.append({"name": name, "description": op["summary"], "method": method.upper(),
                        "path": path, "write": method != "get", "scope": SCOPES[name],
                        "inputSchema": _schema(op)})
    return out


def events_from_spec(spec: dict[str, Any]) -> dict[str, dict[str, str]]:
    return {n: w["post"].get("x-payload", {}) for n, w in spec.get("webhooks", {}).items()}


def spec_gaps(spec: dict[str, Any]) -> list[dict[str, str]]:
    """Deterministic checks a field engineer would send back to the API team."""
    gaps = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            name = op["operationId"]
            if method == "post" and not any(p["name"] == "idempotency_key" for p in op.get("parameters", [])):
                gaps.append({"id": f"idempotency:{name}", "where": f"POST {path}",
                             "gap": "No idempotency key, so a retried webhook can create a duplicate "
                                    "(a second ticket or email).",
                             "ask": "Accept an Idempotency-Key header on write endpoints."})
            if method == "get" and path.count("{") == 0 and not any(
                    p["name"] in ("limit", "cursor", "page") for p in op.get("parameters", [])):
                gaps.append({"id": f"pagination:{name}", "where": f"GET {path}",
                             "gap": "List endpoint has no pagination, so an agent cannot bound how much it reads.",
                             "ask": "Add limit and cursor parameters."})
    if "order.delayed" in spec.get("webhooks", {}) and "order.updated" not in spec.get("webhooks", {}):
        gaps.append({"id": "webhook:order.updated", "where": "webhooks",
                     "gap": "Only created and delayed events exist; status changes need polling.",
                     "ask": "Publish an order.updated event."})
    return gaps
