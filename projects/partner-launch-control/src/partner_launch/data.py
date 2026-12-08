"""Fictional business-formation platform, its partners and the kickoff notes."""

from __future__ import annotations

PARTNERS = {
    "northwind": {
        "name": "Northwind Neobank",
        "key_id": "pk_test_northwind",
        "secret": "sandbox-secret-northwind",
        "agent_token": "agt_test_northwind",
        "scopes": ["orders:write", "orders:read", "pricing:read", "compliance:read"],
        "version": "2026-06-01",
        "reads": ["order_id", "status", "state", "total_cents", "filing_eta_days"],
        "sends": ["entity_type", "state", "business_name", "contact_email"],
        "notes": (
            "Kickoff with Northwind, Tuesday. They want to embed LLC formation in account opening. "
            "Their contract promises customers a filing confirmation the same day. "
            "Their webhook consumer is a queue worker that nobody has made idempotent yet. "
            "Launch is tied to their March marketing campaign and the date cannot move. "
            "Security review of their side has not been scheduled. "
            "They are friendly and like our docs."
        ),
    },
    "ledgerloop": {
        "name": "LedgerLoop Accounting",
        "key_id": "pk_test_ledgerloop",
        "secret": "sandbox-secret-ledgerloop",
        "agent_token": "agt_test_ledgerloop",
        "scopes": ["orders:read", "pricing:read", "compliance:read"],
        "version": "2026-06-01",
        "reads": ["order_id", "status", "annual_report_due"],
        "sends": ["state"],
        "notes": (
            "LedgerLoop wants compliance deadlines inside their bookkeeping app. "
            "They parse our status field with a strict enum and will crash on a new value. "
            "They asked for a custom date format that no other partner uses. "
            "Their engineer who knows the integration leaves next month."
        ),
    },
    "cartfox": {
        "name": "Cartfox Commerce",
        "key_id": "pk_test_cartfox",
        "secret": "sandbox-secret-cartfox",
        "agent_token": "agt_test_cartfox",
        "scopes": ["orders:write", "orders:read", "pricing:read"],
        "version": "2026-06-01",
        "reads": ["order_id", "status", "total_cents"],
        "sends": ["entity_type", "state", "business_name", "contact_email", "expedite"],
        "notes": (
            "Cartfox sells formation to new shop owners at checkout. "
            "Peak traffic is Black Friday week at about forty times a normal day. "
            "No load test has been agreed. "
            "Their legal team still has the data processing addendum."
        ),
    },
}

PRICES = {
    ("llc", "TX"): 30000,
    ("llc", "FL"): 12500,
    ("llc", "DE"): 11000,
    ("llc", "OR"): 10000,
    ("corporation", "TX"): 30000,
    ("corporation", "FL"): 7000,
    ("corporation", "DE"): 10900,
    ("corporation", "OR"): 10000,
}
SERVICE_FEE = 4900
EXPEDITE_FEE = 5000
ETA_DAYS = {"TX": 10, "FL": 7, "DE": 12, "OR": 5}
DEADLINES = {"TX": "05-15", "FL": "05-01", "DE": "06-01", "OR": "anniversary"}

# name -> (type, required) for requests; name -> type (enum as list) for responses
SCHEMA = {
    "request": {
        "entity_type": {"type": ["llc", "corporation"], "required": True},
        "state": {"type": "string", "required": True},
        "business_name": {"type": "string", "required": True},
        "contact_email": {"type": "string", "required": True},
        "expedite": {"type": "boolean", "required": False},
    },
    "response": {
        "order_id": {"type": "string"},
        "status": {"type": ["accepted", "submitted", "approved", "rejected"]},
        "state": {"type": "string"},
        "total_cents": {"type": "integer"},
        "filing_eta_days": {"type": "integer"},
        "annual_report_due": {"type": "string"},
    },
}
