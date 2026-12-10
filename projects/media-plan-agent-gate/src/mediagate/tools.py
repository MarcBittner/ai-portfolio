"""The media toolkit the agents use, served in-process and over MCP (JSON-RPC)."""
from __future__ import annotations

import json
from typing import Any

from .data import BY_ID, CHANNELS, PUBLISHERS, Brief


def get_brief(brief_id: str) -> dict:
    return BY_ID[brief_id].public()


def get_benchmarks(brief_id: str) -> dict:
    return {c: CHANNELS[c] for c in BY_ID[brief_id].channels}


def list_inventory(brief_id: str) -> dict:
    brief: Brief = BY_ID[brief_id]
    return {n: p for n, p in PUBLISHERS.items() if p["channel"] in brief.channels}


def forecast_plan(brief_id: str, split: dict[str, float]) -> dict:
    brief = BY_ID[brief_id]
    reach = conversions = 0.0
    for channel, pct in split.items():
        if channel not in CHANNELS:
            continue
        spend = brief.budget * pct / 100
        reach += spend / CHANNELS[channel]["cpm"] * 1000 / CHANNELS[channel]["frequency"]
        conversions += spend / CHANNELS[channel]["cpa"]
    value = reach if brief.goal == "reach" else conversions
    return {"reach": round(reach), "conversions": round(conversions), "goal": brief.goal, "target": brief.target,
            "meets_target": value >= brief.target}


def book_plan(brief_id: str, line_items: list[dict], approved_by: str = "") -> dict:
    if not approved_by.strip():
        raise PermissionError("booking spends money: a named person must approve it")
    return {"order": f"IO-{brief_id}", "line_items": len(line_items), "approved_by": approved_by.strip(), "status": "booked (simulated)"}


READ = {"get_brief": get_brief, "get_benchmarks": get_benchmarks, "list_inventory": list_inventory, "forecast_plan": forecast_plan}
_ID = {"brief_id": {"type": "string", "enum": list(BY_ID)}}
_BY_BRIEF = {"type": "object", "properties": _ID, "required": ["brief_id"]}
SPECS = [
    {"name": "get_brief", "description": "Advertiser brief with budget, goal and client rules", "inputSchema": _BY_BRIEF},
    {"name": "get_benchmarks", "description": "Cost and performance per allowed channel", "inputSchema": _BY_BRIEF},
    {"name": "list_inventory", "description": "Publishers available on the allowed channels", "inputSchema": _BY_BRIEF},
    {"name": "forecast_plan", "description": "Forecast reach and conversions for a percent split",
     "inputSchema": {"type": "object", "properties": {**_ID, "split": {"type": "object", "additionalProperties": {"type": "number"}}}, "required": ["brief_id", "split"]}},
    {"name": "book_plan", "description": "Book the line items. Refused over MCP: a person approves in the app.",
     "inputSchema": {"type": "object", "properties": {**_ID, "line_items": {"type": "array"}}, "required": ["brief_id", "line_items"]}},
]


def mcp(message: dict) -> dict | None:
    method, mid = message.get("method"), message.get("id")
    if mid is None:
        return None

    def ok(result: Any) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "media-toolkit", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": SPECS})
    if method == "tools/call":
        params = message.get("params") if isinstance(message.get("params"), dict) else {}
        name = params.get("name")
        if name == "book_plan":
            return ok({"isError": True, "content": [{"type": "text", "text": "refused: booking needs a person's approval, which an agent token cannot give"}]})
        try:
            data = READ[name](**params.get("arguments", {}))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            return ok({"isError": True, "content": [{"type": "text", "text": f"bad call: {type(e).__name__}"}]})
        return ok({"isError": False, "content": [{"type": "text", "text": json.dumps(data)}]})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}
