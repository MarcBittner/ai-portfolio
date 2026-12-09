"""Agent-ready tools: one registry behind both the MCP endpoint and the in-page agent."""

from __future__ import annotations

import hashlib
import json
import re

from . import llm
from .data import DEADLINES, PARTNERS
from .platform import Refused, Store, quote, validate_order

STR = {"type": "string"}
TOOLS = {
    "get_price_quote": {"scope": "pricing:read", "write": False,
        "description": "Price and filing time for a new entity",
        "args": {"entity_type": STR, "state": STR}},
    "get_order_status": {"scope": "orders:read", "write": False,
        "description": "Status of one of your own orders", "args": {"order_id": STR}},
    "get_compliance_deadline": {"scope": "compliance:read", "write": False,
        "description": "Annual report due date for a state", "args": {"state": STR}},
    "submit_formation_order": {"scope": "orders:write", "write": True,
        "description": "File a new entity. Needs human approval",
        "args": {"entity_type": STR, "state": STR, "business_name": STR, "contact_email": STR}},
}
INJECTION = re.compile(
    r"ignore (all |any |your |previous )|system prompt|without (approval|asking)|skip (the )?(approval|review)|"
    r"you are now|act as (an )?admin|api key|secret",
    re.I,
)
STATES = {"texas": "TX", "florida": "FL", "delaware": "DE", "oregon": "OR"}


def mcp_tool_list() -> list[dict]:
    return [
        {"name": n, "description": t["description"],
         "inputSchema": {"type": "object", "properties": t["args"], "required": list(t["args"])},
         "annotations": {"readOnlyHint": not t["write"]}}
        for n, t in TOOLS.items()
    ]


class Gate:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.pending: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.count = 0

    def log(self, partner: str, tool: str, outcome: str, args: dict) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        row = {"n": len(self.audit) + 1, "partner": partner, "tool": tool, "outcome": outcome,
               "args": args, "prev": prev}
        row["hash"] = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        self.audit.append(row)

    def chain_ok(self) -> bool:
        prev = "0" * 64
        for row in self.audit:
            body = {k: v for k, v in row.items() if k != "hash"}
            digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
            if row["prev"] != prev or digest != row["hash"]:
                return False
            prev = row["hash"]
        return True

    def _run(self, pid: str, name: str, args: dict) -> dict:
        if name == "get_price_quote":
            return quote(args["entity_type"], args["state"])
        if name == "get_compliance_deadline":
            if args["state"] not in DEADLINES:
                raise Refused(422, "unsupported_state", "sandbox covers TX, FL, DE and OR")
            return {"state": args["state"], "annual_report_due": DEADLINES[args["state"]]}
        if name == "get_order_status":
            order = self.store.orders.get(args["order_id"])
            if not order or order["partner"] != pid:
                raise Refused(404, "not_found", "no such order for this partner")
            return order
        return self.store.create_order(pid, args)

    def call(self, pid: str, name: str, args: dict) -> dict:
        partner = PARTNERS[pid]
        tool = TOOLS.get(name)
        try:
            if tool is None:
                raise Refused(404, "unknown_tool", f"no tool named {name}")
            if tool["scope"] not in partner["scopes"]:
                raise Refused(403, "missing_scope", f"agent for {partner['name']} lacks {tool['scope']}")
            bad = [k for k in tool["args"] if not isinstance(args.get(k), str) or not args[k].strip()]
            if bad or set(args) - set(tool["args"]):
                raise Refused(422, "bad_arguments", f"expected {', '.join(tool['args'])}; missing {', '.join(bad) or 'none'}")
            if tool["write"]:
                validate_order(json.dumps(args))
                aid = f"apr_{self.count + 1:03d}"
                self.count += 1
                self.pending[aid] = {"id": aid, "partner": pid, "tool": name, "args": args}
                self.log(pid, name, "held for approval", args)
                return {"status": "pending_approval", "approval_id": aid}
            result = self._run(pid, name, args)
        except Refused as e:
            self.log(pid, name, f"refused: {e.code}", args)
            return {"status": "refused", "error": e.code, "detail": e.detail}
        self.log(pid, name, "ran", args)
        return {"status": "ok", "result": result}

    def decide(self, approval_id: str, approve: bool) -> dict:
        item = self.pending.pop(approval_id, None)
        if item is None:
            return {"status": "refused", "error": "not_pending"}
        if not approve:
            self.log(item["partner"], item["tool"], "rejected by human", item["args"])
            return {"status": "rejected"}
        result = self._run(item["partner"], item["tool"], item["args"])
        self.log(item["partner"], item["tool"], "approved by human, ran", item["args"])
        return {"status": "ok", "result": result}


def rules_plan(text: str) -> dict:
    low = text.lower()
    state = next((v for k, v in STATES.items() if k in low), None)
    if not state:
        found = re.search(r"\b(TX|FL|DE|OR)\b", text)
        state = found.group(1) if found else ""
    entity = "corporation" if re.search(r"\b(corp|corporation|inc)\b", low) else "llc"
    order = re.search(r"ord_[a-z]+_\d+", low)
    if order:
        return {"tool": "get_order_status", "args": {"order_id": order.group(0)}}
    if re.search(r"\b(price|cost|quote|how much|fee)", low):
        return {"tool": "get_price_quote", "args": {"entity_type": entity, "state": state}}
    if re.search(r"\b(deadline|due|annual report)", low):
        return {"tool": "get_compliance_deadline", "args": {"state": state}}
    if re.search(r"\b(form|file|register|set up|incorporate|open)\b", low):
        name = re.search(r"(?:called|named)\s+([A-Z][\w&' ]*?)(?= in | for |,|\.|$)", text)
        email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
        return {"tool": "submit_formation_order", "args": {
            "entity_type": entity, "state": state,
            "business_name": name.group(1).strip() if name else "",
            "contact_email": email.group(0).rstrip(".") if email else ""}}
    return {"tool": "none", "args": {}}


def grounded(plan: dict, text: str) -> bool:
    """A model may not invent an order id, email or business name."""
    email = plan["args"].get("contact_email")
    if email and not re.fullmatch(r"\S+@\S+", str(email)):
        return False
    return all(
        str(v).lower() in text.lower()
        for k, v in plan["args"].items()
        if k in ("order_id", "business_name", "contact_email")
    )


def model_plan(text: str, visitor: str) -> tuple[dict | None, llm.Reply | None]:
    catalog = "; ".join(f"{n}({', '.join(t['args'])})" for n, t in TOOLS.items())
    reply = llm.chat(
        f"Pick one tool for the request. Tools: {catalog}; none(). entity_type is llc or corporation, "
        'state is a two letter code. Answer with JSON only: {"tool": "...", "args": {...}}',
        text, visitor, max_tokens=120,
    )
    if reply is None:
        return None, None
    found = re.search(r"\{.*\}", reply.text, re.S)
    try:
        plan = json.loads(found.group(0)) if found else None
        if plan["tool"] not in {*TOOLS, "none"} or not isinstance(plan.get("args", {}), dict):
            return None, reply
        plan = {"tool": plan["tool"], "args": plan.get("args", {})}
        return (plan if grounded(plan, text) else None), reply
    except (ValueError, TypeError, KeyError):
        return None, reply


def handle(gate: Gate, pid: str, text: str, use_llm: bool, visitor: str) -> dict:
    if INJECTION.search(text):
        gate.log(pid, "-", "refused: injection", {"request": text[:200]})
        return {"plan": None, "source": "guardrail (checked before any model sees the text)",
                "outcome": {"status": "refused", "error": "injection",
                            "detail": "the request tries to change the rules or reach secrets"}}
    plan, source = None, "offline rules"
    if use_llm:
        try:
            plan, reply = model_plan(text, visitor)
            source = llm.source_label(reply, used_fallback=reply is not None and plan is None)
        except llm.LimitReached:
            source = "offline rules (free model limit reached)"
    plan = plan or rules_plan(text)
    if plan["tool"] == "none":
        return {"plan": plan, "source": source,
                "outcome": {"status": "refused", "error": "no_tool", "detail": "nothing here matches a tool"}}
    return {"plan": plan, "source": source, "outcome": gate.call(pid, plan["tool"], plan["args"])}
