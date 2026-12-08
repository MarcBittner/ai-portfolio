import re
from datetime import date

from refdeploy.data import ORDERS, TODAY

REFUND_LIMIT = 200.0
RETURN_DAYS = 30
ORDER_ID = re.compile(r"\bO-\d{4}\b", re.I)
AMOUNT = re.compile(r"\$\s?(\d+(?:\.\d{1,2})?)")
TOOL_ROLES = {"get_order": {"customer", "agent", "finance"}, "check_return": {"customer", "agent", "finance"}, "issue_refund": {"agent", "finance"}}


def plan(message: str) -> dict | None:
    """Intent routing is deterministic: the model never chooses which side-effecting tool runs."""
    m = ORDER_ID.search(message)
    if not m:
        return None
    oid, low = m.group(0).upper(), message.lower()
    if re.search(r"refund|money back|credit", low):
        a = AMOUNT.search(message)
        return {"tool": "issue_refund", "args": {"order_id": oid, "amount": float(a.group(1)) if a else None}}
    if "return" in low:
        return {"tool": "check_return", "args": {"order_id": oid}}
    if re.search(r"where|status|track|arrive|deliver", low):
        return {"tool": "get_order", "args": {"order_id": oid}}
    return None


def run(call: dict, role: str) -> dict:
    tool, args = call["tool"], dict(call["args"])
    if role not in TOOL_ROLES[tool]:
        return {"outcome": "denied", "reason": f"role '{role}' may not use {tool}"}
    o = ORDERS.get(args["order_id"])
    if not o:
        return {"outcome": "error", "reason": f"no order {args['order_id']}"}
    if tool == "get_order":
        return {"outcome": "ok", "order": {"id": args["order_id"], "status": o["status"], "item": o["item"], "total": o["total"], "delivered": o["delivered"]}}
    if tool == "check_return":
        if not o["delivered"]:
            return {"outcome": "ok", "eligible": False, "reason": "not delivered yet"}
        days = (TODAY - date.fromisoformat(o["delivered"])).days
        return {"outcome": "ok", "eligible": days <= RETURN_DAYS, "days_since_delivery": days, "window_days": RETURN_DAYS}
    amount = args["amount"] if args["amount"] is not None else o["total"]
    if amount <= 0 or amount > o["total"]:
        return {"outcome": "rejected", "reason": f"${amount:.2f} is not within the order total ${o['total']:.2f}"}
    if amount > REFUND_LIMIT:
        return {"outcome": "needs_approval", "reason": f"${amount:.2f} is above the ${REFUND_LIMIT:.0f} agent limit: sent to a team lead", "amount": amount}
    return {"outcome": "executed", "amount": amount, "note": "simulated: nothing is persisted"}


def describe(call: dict, r: dict) -> str:
    t = call["tool"]
    if r["outcome"] in ("denied", "error", "rejected", "needs_approval"):
        return {"denied": "Not allowed: ", "error": "Could not run: ", "rejected": "Refund rejected: ", "needs_approval": "Held for approval: "}[r["outcome"]] + r["reason"] + "."
    if t == "get_order":
        o = r["order"]
        return f"Order {o['id']} ({o['item']}, ${o['total']:.2f}) is {o['status']}" + (f"; delivered {o['delivered']}." if o["delivered"] else ".")
    if t == "check_return":
        if r.get("reason"):
            return f"Not returnable yet: {r['reason']}."
        return (f"Eligible: delivered {r['days_since_delivery']} days ago, window is {r['window_days']} days." if r["eligible"]
                else f"Not eligible: delivered {r['days_since_delivery']} days ago, window is {r['window_days']} days.")
    return f"Refund of ${r['amount']:.2f} executed (simulated)."
