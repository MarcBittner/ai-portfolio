"""Fictional accounts, callers and requirement samples. No real customer data."""
from __future__ import annotations

CRM = {
    "10042": {"account": "10042", "name": "Dana Whitlock", "phone": "+15125550142", "tier": "business"},
    "00513": {"account": "00513", "name": "Priya Raman", "phone": "+15125550177", "tier": "standard"},
}
BILLING = {"10042": 128.40, "513": 64.15}
CONTRACT = {
    "crm.lookup": ["account", "name"],
    "billing.balance": ["balance_due"],
    "payments.charge": ["id", "status"],
    "crm.note": ["id"],
    "crm.create_callback": ["id"],
}
VALID_TOKEN = "tok_live_2"
STALE_TOKEN = "tok_stale_1"

SCENARIOS = {
    "healthy": "Every API answers on the first try.",
    "token_expired": "The cached OAuth token was revoked on the provider side; the first CRM call returns 401.",
    "rate_limited": "Billing answers 429 with Retry-After: 2 on its first two calls.",
    "slow_payment": "The payment API charges the card, then takes 9 s to answer; the IVR waits 4 s.",
    "field_renamed": "Billing shipped a new API version: balance_due is now amount_due.",
    "dirty_account_id": "CRM keeps the account as 00513, billing keys it as 513.",
}
CALLERS = {
    "10042": {"ani": "+15125550142", "account": "10042", "truth_balance": 128.40},
    "00513": {"ani": "+15125550177", "account": "00513", "truth_balance": 64.15},
}
SCENARIO_CALLER = {k: "10042" for k in SCENARIOS} | {"dirty_account_id": "00513"}

SAMPLES = [
    {"id": "billing_pay",
     "title": "Pay-by-phone with CRM sync",
     "text": "Callers enter their five digit account number and we look the account up in our CRM. They can hear their balance from billing "
             "or pay it by card. After a payment we must log a note on the CRM account. Outside business hours offer a callback. "
             "A payment must never be charged twice."},
    {"id": "balance_only",
     "title": "Balance line, no payments",
     "text": "Customers key in their account number and hear the amount due from the billing system. We do not take payments by phone "
             "and we do not want callbacks. Anything unusual goes to an agent."},
    {"id": "after_hours",
     "title": "After-hours callback desk",
     "text": "During working hours route callers to the agent queue. After hours let the caller leave a callback number and create the "
             "callback in the CRM. No payments, no balance."},
]
