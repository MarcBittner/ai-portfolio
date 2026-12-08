"""Integration plan from a profile and the replay findings. Days are planning defaults, shown as such."""

from __future__ import annotations

import math

STEPS = {
    "shopify": [("Install the payment app and map the checkout extension", 1.0), ("Webhook endpoint with signature check", 0.5)],
    "bigcommerce": [("Register the payment provider and checkout script", 1.5), ("Webhook endpoint with signature check", 0.5)],
    "custom": [("Agree the server-to-server checkout API contract", 2.0), ("Webhook endpoint with signature check", 0.5),
               ("Merchant builds the redirect and return flow", 2.0)],
    "unknown": [],
}
COMMON = [("Sandbox order: authorize, capture, refund, void", 0.5), ("Compliance review of the checkout copy and receipts", 1.0),
          ("Go-live checklist and first-live-order watch", 0.5)]
FINDING_FIX = {
    "duplicate_delivery": ("Make the order handler idempotent on the event id", 0.5),
    "out_of_order": ("Order events by their own time, not arrival time", 0.5),
    "capture_without_auth": ("Reject captures with no matching authorization", 0.5),
    "refund_before_capture": ("Hold refunds until the capture is recorded", 0.5),
    "over_capture": ("Cap capture at the authorized amount", 0.5),
    "over_refund": ("Cap refunds at the captured amount", 0.5),
    "auth_expired": ("Re-authorize before capture when the window has passed", 1.0),
    "total_mismatch": ("Reconcile split tenders to the order total before fulfilment", 1.0),
}
QUESTION = {
    "platform": "Which storefront platform does the checkout run on?",
    "gateway": "Which payment gateway processes the cards today?",
    "capture": "Do you charge at checkout or when the order ships?",
}


def build(profile: dict, findings: list[dict], unknown: list[str]) -> dict:
    plat = profile["platform"]["value"]
    steps = list(STEPS[plat]) + list(COMMON)
    if profile["recurring"]["value"]:
        steps.append(("Subscription renewals: stored-credential charge and failed-payment retry rules", 1.5))
    if profile["split_tender"]["value"]:
        steps.append(("Split tender: HSA/FSA portion plus card remainder, one order total", 1.0))
    if profile["capture"]["value"] == "on_ship":
        steps.append(("Authorize-now, capture-on-ship with re-authorization", 1.0))
    seen = set()
    for f in findings:
        if f["code"] not in seen:
            seen.add(f["code"])
            steps.append(FINDING_FIX[f["code"]])
    days = math.fsum(d for _, d in steps)
    return {
        "steps": [{"step": s, "days": d} for s, d in steps],
        "days": round(days, 1),
        "calendar_days": math.ceil(days / 0.8) if plat != "unknown" else None,
        "questions": [QUESTION[k] for k in unknown],
        "errors": sum(f["severity"] == "error" for f in findings),
        "warnings": sum(f["severity"] == "warn" for f in findings),
        "ready": plat != "unknown" and not unknown,
    }
