"""The verdict is decided by rules over case facts and cited policy; the model never decides."""

from __future__ import annotations

REFUND_LIMIT = 500.0


def decide(case: dict) -> dict:
    cites: list[str] = []
    if case["fraud_flag"]:
        return {"verdict": "block_and_review", "cites": ["P6"], "needs_approval": True,
                "reason": "Account carries a card-compromise flag."}
    reason = case["reason"]
    if reason == "unauthorized":
        if case["chip_pin"]:
            return {"verdict": "deny", "cites": ["P8"], "needs_approval": False,
                    "reason": "Completed with chip and PIN on a known device."}
        if case["days_since_txn"] > 60:
            return {"verdict": "route_manual", "cites": ["P2"], "needs_approval": False,
                    "reason": f"Reported {case['days_since_txn']} days after the transaction."}
        verdict, cites = "refund", ["P1"]
    elif reason == "duplicate":
        if not case["duplicate_of"]:
            return {"verdict": "deny", "cites": ["P3"], "needs_approval": False,
                    "reason": "No matching charge within 24 hours."}
        verdict, cites = "refund", ["P3"]
    elif reason == "not_delivered":
        if case["days_past_delivery"] < 15:
            return {"verdict": "wait", "cites": ["P4"], "needs_approval": False,
                    "reason": f"Only {case['days_past_delivery']} days past the delivery date."}
        verdict, cites = "refund", ["P4"]
    elif reason == "cancelled_subscription":
        if not case["cancel_proof"]:
            return {"verdict": "deny", "cites": ["P7"], "needs_approval": False,
                    "reason": "No proof of cancellation supplied."}
        verdict, cites = "refund", ["P7"]
    else:
        return {"verdict": "route_manual", "cites": [], "needs_approval": False,
                "reason": "Unrecognised dispute reason."}
    if case["amount"] > REFUND_LIMIT:
        return {"verdict": verdict, "cites": [*cites, "P5"], "needs_approval": True,
                "reason": f"Refund of {case['amount']:.2f} exceeds the {REFUND_LIMIT:.0f} limit."}
    return {"verdict": verdict, "cites": cites, "needs_approval": False,
            "reason": "Within operator authority."}
