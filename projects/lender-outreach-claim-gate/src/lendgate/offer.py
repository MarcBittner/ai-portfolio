"""Who qualifies for what. Plain code: the model never decides eligibility, price or amount."""
from __future__ import annotations

import re

OPT_OUT = r"\b(stop (email|text|call|contact|messag)\w*|unsubscribe|remove me|do not contact|leave me alone)|^\s*stop[.!]?\s*$"


def wants_out(message: str) -> bool:
    return bool(re.search(OPT_OUT, message.lower()))


def match(lead: dict, sheet: dict) -> dict:
    """Pick the cheaper product the lead qualifies for; say why the others do not fit."""
    reasons = []
    for key in ("term", "advance"):
        p = sheet[key]
        short = []
        if lead["months"] < p["min_months"]:
            short.append(f"{lead['months']} months in business, needs {p['min_months']}")
        if lead["revenue"] < p["min_revenue"]:
            short.append(f"${lead['revenue']:,} monthly revenue, needs ${p['min_revenue']:,}")
        if lead["ask"] < p["min_amount"]:
            short.append(f"asks ${lead['ask']:,}, smallest {p['name']} is ${p['min_amount']:,}")
        if not short:
            amount = min(lead["ask"], p["max_amount"])
            return {"product": key, "amount": amount, "why": reasons + [f"qualifies for the {p['name']} up to ${amount:,}"]}
        reasons.append(f"no {p['name']}: {'; '.join(short)}")
    return {"product": None, "amount": 0, "why": reasons}
