"""Model Context Protocol server: JSON-RPC 2.0 over HTTP POST (initialize, ping, tools/list, tools/call)."""

import json

from tokenledger import __version__
from tokenledger.service import Denied, Service

PROTOCOL = "2025-03-26"
S = {"type": "string"}
TOOLS = {
    "get_budget_status": ("Budget, spend to date, projection and state for one team or all teams.", "read",
                          {"team": S}, []),
    "forecast_spend": ("Month-end spend forecast with a low/high band for a team.", "read", {"team": S}, ["team"]),
    "chargeback_report": ("Month-to-date chargeback by cost centre and GL code, shared pool allocated, plus spend anomalies.",
                          "read", {}, []),
    "request_budget_increase": ("Ask for more budget. Does not change any budget; needs approval by other people.", "request",
                                {"team": S, "amount": {"type": "number"}, "reason": S}, ["team", "amount", "reason"]),
    "approve_budget_increase": ("Approve a pending request as the caller's role. Never the requester.", "approve",
                                {"request_id": S}, ["request_id"]),
}


def _err(mid, code, msg):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": msg}}


def call(svc: Service, p, name: str, a: dict):
    if name == "get_budget_status":
        return svc.budget_status(p, a.get("team"))
    if name == "forecast_spend":
        return svc.forecast(p, a.get("team", ""))
    if name == "chargeback_report":
        return svc.chargeback(p)
    if name == "request_budget_increase":
        return svc.request_increase(p, a.get("team", ""), float(a.get("amount", 0)), str(a.get("reason", "")))
    if name == "approve_budget_increase":
        return svc.approve(p, a.get("request_id", ""))
    raise Denied("input", f"unknown tool {name}")


def handle(svc: Service, token: str | None, msg: object) -> dict | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _err(None, -32600, "invalid request")
    if "id" not in msg:
        return None
    mid, method, params = msg["id"], msg["method"], msg.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": PROTOCOL, "capabilities": {"tools": {}},
                "serverInfo": {"name": "agent-token-spend-chargeback-mcp", "version": __version__}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    p = svc.principal(token)
    if method == "tools/list":
        if p is None:
            return _err(mid, -32001, "unauthorized: bearer token required")
        tools = [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": props, "required": req}}
                 for n, (d, scope, props, req) in TOOLS.items() if scope in p["scopes"]]
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": tools}}
    if method == "tools/call":
        try:
            out = call(svc, p, params.get("name"), params.get("arguments") or {})
        except Denied as e:
            return {"jsonrpc": "2.0", "id": mid, "result": {"isError": True, "content": [
                {"type": "text", "text": json.dumps({"denied_by": e.control, "message": e.message})}]}}
        return {"jsonrpc": "2.0", "id": mid, "result": {"isError": False, "content": [
            {"type": "text", "text": json.dumps(out)}]}}
    return _err(mid, -32601, f"method not found: {method}")
