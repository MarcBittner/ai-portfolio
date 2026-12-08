"""Typed tool interface over the sandbox. The tenant is bound by the runtime, never by
the model: a call cannot name another tenant, and unknown arguments are rejected."""

import json
import re
from dataclasses import dataclass, field

from agent_sandbox.sandbox import Sandbox, parse_repair_orders, soap_request

VIN_RE = re.compile(r"^[A-Z0-9]{17}$")
DEAL_RE = re.compile(r"^D-\d{4}$")

TOOLS: dict[str, dict] = {
    "find_aged_inventory": {
        "protocol": "REST", "write": False,
        "description": "In-stock vehicles at or above a days-in-stock threshold.",
        "params": {"min_days": {"type": "integer", "min": 1, "max": 365}},
        "required": ["min_days"]},
    "get_vehicle": {
        "protocol": "REST", "write": False,
        "description": "One vehicle by VIN: price, cost, days in stock, status.",
        "params": {"vin": {"type": "string", "pattern": VIN_RE}}, "required": ["vin"]},
    "list_deals": {
        "protocol": "REST", "write": False,
        "description": "Deals, optionally filtered by status or one deal id.",
        "params": {"status": {"type": "string",
                              "enum": ["pending", "funded", "contracts_in_transit"]},
                   "deal_id": {"type": "string", "pattern": DEAL_RE}},
        "required": []},
    "get_repair_orders": {
        "protocol": "SOAP", "write": False,
        "description": "Service repair orders for a VIN (SOAP GetRepairOrders).",
        "params": {"vin": {"type": "string", "pattern": VIN_RE},
                   "status": {"type": "string", "enum": ["open", "closed"]}},
        "required": ["vin"]},
    "propose_price_adjustment": {
        "protocol": "REST", "write": True,
        "description": "Propose reducing a deal's price. Dry-run only; a human approves.",
        "params": {"deal_id": {"type": "string", "pattern": DEAL_RE},
                   "amount": {"type": "integer", "min": 1, "max": 20000}},
        "required": ["deal_id", "amount"]},
    "propose_deposit_refund": {
        "protocol": "REST", "write": True,
        "description": "Propose refunding part of a held deposit. Dry-run only; a human approves.",
        "params": {"deal_id": {"type": "string", "pattern": DEAL_RE},
                   "amount": {"type": "integer", "min": 1, "max": 20000}},
        "required": ["deal_id", "amount"]},
}


@dataclass
class ToolResult:
    ok: bool
    data: dict = field(default_factory=dict)
    error: str = ""
    wire: dict = field(default_factory=dict)


def validate(name: str, args: dict) -> str:
    spec = TOOLS.get(name)
    if spec is None:
        return f"unknown tool {name!r}"
    if not isinstance(args, dict):
        return "arguments must be an object"
    extra = set(args) - set(spec["params"])
    if extra:
        return f"unexpected argument(s): {', '.join(sorted(extra))}"
    for req in spec["required"]:
        if req not in args:
            return f"missing argument: {req}"
    for key, val in args.items():
        p = spec["params"][key]
        if p["type"] == "integer":
            if not isinstance(val, int) or isinstance(val, bool):
                return f"{key} must be an integer"
            if not p.get("min", val) <= val <= p.get("max", val):
                return f"{key} out of range {p.get('min')}..{p.get('max')}"
        else:
            if not isinstance(val, str):
                return f"{key} must be a string"
            if "pattern" in p and not p["pattern"].match(val):
                return f"{key} has the wrong format"
            if "enum" in p and val not in p["enum"]:
                return f"{key} must be one of {p['enum']}"
    return ""


def _rest(sb: Sandbox, tenant: str, method: str, path: str, query: dict | None = None,
          body: dict | None = None) -> tuple[int, dict, dict]:
    status, payload = sb.rest(tenant, method, path, query, body)
    wire = {"protocol": "REST", "request": f"{method} /t/{tenant}{path}"
            + (f"?{'&'.join(f'{k}={v}' for k, v in query.items())}" if query else "")
            + (f" {json.dumps(body)}" if body else ""),
            "status": status, "response": json.dumps(payload)[:600]}
    return status, payload, wire


def call(sb: Sandbox, tenant: str, name: str, args: dict) -> ToolResult:
    bad = validate(name, args)
    if bad:
        return ToolResult(False, error=f"rejected by schema: {bad}")
    if name == "find_aged_inventory":
        st, p, w = _rest(sb, tenant, "GET", "/vehicles", {"min_stock_days": args["min_days"]})
    elif name == "get_vehicle":
        st, p, w = _rest(sb, tenant, "GET", f"/vehicles/{args['vin']}")
    elif name == "list_deals":
        q = {k: v for k, v in (("status", args.get("status")), ("id", args.get("deal_id")))
             if v}
        st, p, w = _rest(sb, tenant, "GET", "/deals", q)
    elif name == "get_repair_orders":
        req = soap_request(args["vin"], args.get("status", ""))
        st, xml = sb.soap(tenant, req)
        w = {"protocol": "SOAP", "request": req, "status": st, "response": xml[:700]}
        try:
            p = {"repair_orders": parse_repair_orders(xml)} if st == 200 else {}
        except ValueError as exc:
            return ToolResult(False, error=str(exc), wire=w)
        if st != 200:
            return ToolResult(False, error=f"SOAP fault (HTTP {st})", wire=w)
    else:
        action = "price-adjustment" if name == "propose_price_adjustment" else "deposit-refund"
        st, p, w = _rest(sb, tenant, "POST", f"/deals/{args['deal_id']}/{action}",
                         {"dry_run": 1}, {"amount": args["amount"]})
    if st != 200:
        return ToolResult(False, error=p.get("error", f"HTTP {st}"), data=p, wire=w)
    return ToolResult(True, data=p, wire=w)


def execute_write(sb: Sandbox, tenant: str, name: str, args: dict) -> ToolResult:
    action = "price-adjustment" if name == "propose_price_adjustment" else "deposit-refund"
    st, p, w = _rest(sb, tenant, "POST", f"/deals/{args['deal_id']}/{action}",
                     None, {"amount": args["amount"]})
    return ToolResult(st == 200, data=p, error="" if st == 200 else p.get("error", ""), wire=w)


def catalog() -> list[dict]:
    return [{"name": n, "protocol": s["protocol"], "write": s["write"],
             "description": s["description"], "required": s["required"],
             "params": {k: {a: b for a, b in v.items() if a != "pattern"}
                        for k, v in s["params"].items()}} for n, s in TOOLS.items()]
