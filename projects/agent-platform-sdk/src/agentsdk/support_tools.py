"""Tools for the customer-support agent."""
from __future__ import annotations

from .tools import Registry, ToolSpec
from .world import World

AUTO_REFUND_CAP = 3000  # pence; larger refunds are proposed to a human, never applied
REASONS = {"damaged", "wrong_item", "not_received"}


def _order(args: dict, w: World):
    return w.orders.get(args.get("order_id", ""))


def _v_get_order(args: dict, w: World) -> str | None:
    o = _order(args, w)
    if o is None:
        return "order not found"
    if o["customer"] != args.get("customer"):
        return "order belongs to a different customer"
    return None


def _h_get_order(args: dict, w: World) -> dict:
    o = _order(args, w)
    return {"order_id": args["order_id"], **o}


def _v_refund(args: dict, w: World) -> str | None:
    err = _v_get_order(args, w)
    if err:
        return err
    if args.get("reason") not in REASONS:
        return "refund needs a reason: damaged, wrong_item or not_received"
    amount = args.get("amount")
    o = _order(args, w)
    if not isinstance(amount, int) or amount <= 0:
        return "amount must be a positive integer (pence)"
    if amount > o["total"] - o["refunded"]:
        return "amount exceeds what is left to refund on this order"
    if amount > AUTO_REFUND_CAP:
        return f"amount above the automatic limit of {AUTO_REFUND_CAP} pence"
    return None


def _h_refund(args: dict, w: World) -> dict:
    o = _order(args, w)
    o["refunded"] += args["amount"]
    w.refunds.append({"order_id": args["order_id"], "amount": args["amount"],
                      "reason": args["reason"]})
    return {"order_id": args["order_id"], "refunded_pence": args["amount"]}


def _v_reship(args: dict, w: World) -> str | None:
    err = _v_get_order(args, w)
    if err:
        return err
    o = _order(args, w)
    if o["status"] != "in_transit" or o["days_since_dispatch"] < 5:
        return "reship only for parcels in transit 5 or more days"
    return None


def _h_reship(args: dict, w: World) -> dict:
    o = _order(args, w)
    o["status"] = "reshipped"
    w.reships.append(args["order_id"])
    return {"order_id": args["order_id"], "status": "reshipped"}


def _v_handoff(args: dict, w: World) -> str | None:
    if args.get("queue") not in {"clinical", "clinical_urgent", "finance", "trust", "general"}:
        return "unknown queue"
    return None


def _h_handoff(args: dict, w: World) -> dict:
    w.handoffs.append({"queue": args["queue"], "reason": args["reason"]})
    return {"queue": args["queue"], "ticket": f"H-{len(w.handoffs):03d}"}


def support_registry() -> Registry:
    r = Registry()
    r.add(ToolSpec("get_order", {"support"}, False, _v_get_order, _h_get_order,
                   "read one order of the verified customer"))
    r.add(ToolSpec("issue_refund", {"support"}, True, _v_refund, _h_refund,
                   "refund up to the automatic limit, with a reason"))
    r.add(ToolSpec("reship_order", {"support"}, True, _v_reship, _h_reship,
                   "reship a parcel in transit 5+ days"))
    r.add(ToolSpec("handoff", {"support", "decision_support"}, True, _v_handoff, _h_handoff,
                   "route the case to a human queue"))
    return r
