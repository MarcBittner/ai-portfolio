"""Replay a merchant's payment webhooks against a small order state machine.

AUTH_WINDOW_DAYS are illustrative defaults for this demo, not any provider's current terms.
"""

from __future__ import annotations

AUTH_WINDOW_DAYS = {"shopify_payments": 7, "stripe": 7, "braintree": 7, "authorizenet": 30, "adyen": 28, "paypal": 3}
DEFAULT_WINDOW = 7
TYPES = ("authorized", "captured", "refunded", "voided")
SEVERITY = {"duplicate_delivery": "warn", "capture_without_auth": "error", "refund_before_capture": "error",
            "over_capture": "error", "over_refund": "error", "auth_expired": "error",
            "total_mismatch": "error", "out_of_order": "warn"}


def validate_shape(events: list[dict]) -> str | None:
    for i, e in enumerate(events):
        if not isinstance(e, dict) or not {"id", "order", "type", "amount_cents", "t_hours"} <= e.keys():
            return f"event {i}: needs id, order, type, amount_cents, t_hours"
        if e["type"] not in TYPES:
            return f"event {i}: type must be one of {', '.join(TYPES)}"
        if not isinstance(e["amount_cents"], int) or e["amount_cents"] < 0:
            return f"event {i}: amount_cents must be a non-negative integer"
    return None


def replay(events: list[dict], gateway: str = "unknown", order_totals: dict[str, int] | None = None) -> list[dict]:
    """Findings, in delivery order. Webhooks are processed as delivered; t_hours is when the payment event happened."""
    window_h = AUTH_WINDOW_DAYS.get(gateway, DEFAULT_WINDOW) * 24
    seen: set[str] = set()
    orders: dict[str, dict] = {}
    out: list[dict] = []
    last_t: dict[str, float] = {}

    def flag(code: str, e: dict, detail: str) -> None:
        out.append({"code": code, "severity": SEVERITY[code], "event": e["id"], "order": e["order"], "detail": detail})

    for e in events:
        if e["id"] in seen:
            flag("duplicate_delivery", e, f"{e['id']} was delivered twice: the handler must be idempotent on the event id")
            continue
        seen.add(e["id"])
        prev = last_t.get(e["order"])
        if prev is not None and e["t_hours"] < prev:
            flag("out_of_order", e, f"{e['id']} happened at hour {e['t_hours']} but arrived after hour {prev}: do not trust arrival order")
        last_t[e["order"]] = max(prev or 0, e["t_hours"])
        o = orders.setdefault(e["order"], {"auth": 0, "auth_t": None, "cap": 0, "ref": 0})
        a = e["amount_cents"]
        if e["type"] == "authorized":
            o["auth"] += a
            o["auth_t"] = e["t_hours"] if o["auth_t"] is None else o["auth_t"]
        elif e["type"] == "captured":
            if o["auth_t"] is None:
                flag("capture_without_auth", e, f"capture of {a} cents on {e['order']} with no authorization seen")
            else:
                if e["t_hours"] - o["auth_t"] > window_h:
                    flag("auth_expired", e, f"captured {round(e['t_hours'] - o['auth_t'])} hours after authorization; "
                                            f"the window for {gateway} is {window_h} hours")
                if o["cap"] + a > o["auth"]:
                    flag("over_capture", e, f"captured {o['cap'] + a} cents against {o['auth']} authorized")
            o["cap"] += a
        elif e["type"] == "refunded":
            if o["cap"] == 0:
                flag("refund_before_capture", e, f"refund of {a} cents on {e['order']} before any capture")
            elif o["ref"] + a > o["cap"]:
                flag("over_refund", e, f"refunds total {o['ref'] + a} cents against {o['cap']} captured")
            o["ref"] += a
    for oid, total in (order_totals or {}).items():
        o = orders.get(oid)
        if o and o["cap"] and o["cap"] != total:
            out.append({"code": "total_mismatch", "severity": SEVERITY["total_mismatch"], "event": "", "order": oid,
                        "detail": f"{oid} total is {total} cents but {o['cap']} was captured across tenders"})
    return out
