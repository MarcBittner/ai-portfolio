"""Invented tenants, records and the attack plan for each endpoint."""
import copy

_DB = {
    "accounts": {
        "acc_100": {"id": "acc_100", "org": "northwind", "balance": 250_000},
        "acc_900": {"id": "acc_900", "org": "bluefin", "balance": 80_000},
    },
    "transfers": {"tr_551": {"id": "tr_551", "org": "northwind", "amount": 42_000, "beneficiary": "Harbor Supply Co", "iban": "XX00 TEST 0000 4421"}},
    "payments": {"pay_7": {"id": "pay_7", "org": "northwind", "amount": 9_500, "status": "settled"}},
    "payouts": {
        "po_12": {"id": "po_12", "org": "northwind", "amount": 120_000, "created_by": "ana", "status": "pending"},
        "po_13": {"id": "po_13", "org": "northwind", "amount": 3_000, "created_by": "omar", "status": "pending"},
    },
    "webhooks": {"wh_3": {"id": "wh_3", "org": "northwind", "url": "https://hooks.northwind.example/pay", "enabled": True, "signature_required": True}},
    "rates": {"USD-EUR": 0.92},
}


def fresh_db():
    return copy.deepcopy(_DB)


CALLERS = {
    "olive": {"kind": "user", "name": "olive", "org": "northwind", "role": "operator", "label": "operator at Northwind"},
    "vic": {"kind": "user", "name": "vic", "org": "northwind", "role": "viewer", "label": "read-only viewer at Northwind"},
    "ana": {"kind": "user", "name": "ana", "org": "northwind", "role": "approver", "label": "approver at Northwind who created payout po_12"},
    "mal": {"kind": "user", "name": "mal", "org": "bluefin", "role": "operator", "label": "operator at Bluefin, a different customer"},
    "reporting": {"kind": "service", "name": "reporting", "label": "the internal reporting service"},
    "settlement": {"kind": "service", "name": "settlement", "label": "the internal settlement service"},
}

# attack and normal are (caller, request).
ENDPOINTS = [
    {"name": "adjust_ledger", "route": "POST /internal/ledger/adjust", "kind": "service-to-service auth", "severity": "critical", "vulnerable": True,
     "story": "Any internal service can credit an account, not only settlement.",
     "attack": ("reporting", {"account": "acc_900", "amount": 1_000_000}), "normal": ("settlement", {"account": "acc_100", "amount": 500})},
    {"name": "create_transfer", "route": "POST /transfers", "kind": "object-level authorization", "severity": "critical", "vulnerable": True,
     "story": "An operator can send money out of another customer's account.",
     "attack": ("mal", {"source": "acc_100", "amount": 200_000}), "normal": ("olive", {"source": "acc_100", "amount": 100})},
    {"name": "approve_payout", "route": "POST /payouts/{id}/approve", "kind": "business logic (two-person rule)", "severity": "high", "vulnerable": True,
     "story": "The person who created a payout can approve it alone.",
     "attack": ("ana", {"id": "po_12"}), "normal": ("ana", {"id": "po_13"})},
    {"name": "refund_payment", "route": "POST /payments/{id}/refund", "kind": "function-level authorization", "severity": "high", "vulnerable": True,
     "story": "A read-only user can refund a settled payment.",
     "attack": ("vic", {"id": "pay_7"}), "normal": ("olive", {"id": "pay_7"})},
    {"name": "update_webhook", "route": "PATCH /webhooks/{id}", "kind": "mass assignment", "severity": "high", "vulnerable": True,
     "story": "The request body can switch off webhook signature checking.",
     "attack": ("olive", {"id": "wh_3", "body": {"signature_required": False}}), "normal": ("olive", {"id": "wh_3", "body": {"url": "https://hooks.northwind.example/v2"}})},
    {"name": "get_transfer", "route": "GET /transfers/{id}", "kind": "object-level authorization", "severity": "high", "vulnerable": True,
     "story": "Any customer can read any transfer, with the beneficiary's bank details.",
     "attack": ("mal", {"id": "tr_551"}), "normal": ("olive", {"id": "tr_551"})},
    {"name": "get_balance", "route": "GET /accounts/{account}/balance", "kind": "look-alike", "severity": "none", "vulnerable": False,
     "story": "Has no permission call, but only ever looks inside the caller's own accounts.",
     "attack": ("mal", {"account": "acc_100"}), "normal": ("olive", {"account": "acc_100"})},
    {"name": "get_fx_rate", "route": "GET /fx/{pair}", "kind": "look-alike", "severity": "none", "vulnerable": False,
     "story": "Open to anyone on purpose: it is a public exchange rate.",
     "attack": None, "normal": ("mal", {"pair": "USD-EUR"})},
]

BY_NAME = {e["name"]: e for e in ENDPOINTS}

SAMPLE_REPORT = ("Hi, I signed up for my own account on your sandbox. When I call the transfers endpoint with an id that is not mine "
                 "I get the whole record back, including who is being paid and their IBAN. Is this expected?")

CHECK_SAMPLE = '''def cancel_payout(db, who, req):
    payout = db["payouts"][req["id"]]
    payout["status"] = "cancelled"
    return payout
'''
