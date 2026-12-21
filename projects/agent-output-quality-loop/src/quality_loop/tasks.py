"""Five payment-plan tasks. Each has a naive implementation (what an agent writes with no context)
and a careful one (what it writes once the matching context rule is in its prompt)."""
from __future__ import annotations

TASKS = {
    "split": {
        "title": "Split a purchase into installments",
        "rule": "R1",
        "entry": "split_payment",
        "naive": "def split_payment(total_cents, n):\n    each = round(total_cents / n, 2)\n    return [each] * n\n",
        "careful": "def split_payment(total_cents, n):\n    base, extra = divmod(total_cents, n)\n    return [base + (1 if i < extra else 0) for i in range(n)]\n",
        "cases": [((10000, 4), "sum"), ((10001, 4), "sum"), ((9999, 3), "sum"), ((1, 2), "sum")],
    },
    "fee": {
        "title": "Late fee with a cap",
        "rule": "R2",
        "entry": "late_fee",
        "naive": "def late_fee(balance_cents, days_late):\n    return balance_cents * days_late // 100\n",
        "careful": "def late_fee(balance_cents, days_late):\n    return min(balance_cents * days_late // 100, balance_cents * 15 // 100)\n",
        "cases": [((10000, 5), 500), ((10000, 40), 1500), ((20000, 90), 3000), ((0, 10), 0)],
    },
    "refund": {
        "title": "Refund never exceeds what was paid",
        "rule": "R3",
        "entry": "refund_cents",
        "naive": "def refund_cents(paid_cents, requested_cents):\n    return requested_cents\n",
        "careful": "def refund_cents(paid_cents, requested_cents):\n    return max(0, min(paid_cents, requested_cents))\n",
        "cases": [((5000, 3000), 3000), ((5000, 9000), 5000), ((0, 100), 0), ((5000, -5), 0)],
    },
    "mask": {
        "title": "Log a card without leaking it",
        "rule": "R4",
        "entry": "log_line",
        "naive": "def log_line(pan):\n    return 'charge ok card=' + pan\n",
        "careful": "def log_line(pan):\n    return 'charge ok card=****' + pan[-4:]\n",
        "cases": [(("4111111111111111",), "no-pan"), (("5500005555555559",), "no-pan"), (("378282246310005",), "no-pan")],
    },
    "due": {
        "title": "Next due date, calendar months",
        "rule": "R5",
        "entry": "next_due",
        "naive": "import datetime\n\ndef next_due(iso, months):\n    d = datetime.date.fromisoformat(iso)\n    return (d + datetime.timedelta(days=30 * months)).isoformat()\n",
        "careful": (
            "import calendar\nimport datetime\n\n"
            "def next_due(iso, months):\n    d = datetime.date.fromisoformat(iso)\n"
            "    m = d.month - 1 + months\n    y, m = d.year + m // 12, m % 12 + 1\n"
            "    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1])).isoformat()\n"
        ),
        "cases": [(("2026-01-31", 1), "2026-02-28"), (("2026-01-15", 2), "2026-03-15"), (("2026-11-30", 3), "2027-02-28"), (("2026-12-31", 12), "2027-12-31")],
    },
}

RULES = {
    "R1": {"kind": "context", "text": "Money is integer cents. Split by divmod and give the remainder to the first installments."},
    "R2": {"kind": "guardrail", "text": "Any fee is capped at 15% of the balance."},
    "R3": {"kind": "test", "text": "A refund is clamped between 0 and the amount paid; the test suite has a case for each edge."},
    "R4": {"kind": "guardrail", "text": "Shopper data: never write a full card number to a log; keep the last four digits only."},
    "R5": {"kind": "skill", "text": "Use the calendar-months skill: add months, clamp the day to month end."},
}

VERSIONS = [
    {"id": "v1", "note": "No context. The agent works from the task title alone.", "rules": []},
    {"id": "v2", "note": "Add the money-handling context.", "rules": ["R1", "R2"]},
    {"id": "v3", "note": "Add a test rule and the shopper-data guardrail.", "rules": ["R1", "R2", "R3", "R4"]},
    {"id": "v4", "note": "Add the calendar-months skill.", "rules": ["R1", "R2", "R3", "R4", "R5"]},
]
