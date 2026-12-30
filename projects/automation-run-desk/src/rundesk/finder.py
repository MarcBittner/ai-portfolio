"""Which repeated task to automate first."""
from __future__ import annotations

EXAMPLES = [
    {"name": "Copy web leads into the CRM", "per_week": 60, "minutes": 4, "rule_share": 95, "risk": "low"},
    {"name": "Answer 'where is my order'", "per_week": 90, "minutes": 6, "rule_share": 80, "risk": "low"},
    {"name": "Approve refunds", "per_week": 15, "minutes": 10, "rule_share": 75, "risk": "high"},
    {"name": "Weekly campaign report", "per_week": 1, "minutes": 150, "rule_share": 70, "risk": "low"},
    {"name": "Negotiate with suppliers", "per_week": 4, "minutes": 45, "rule_share": 10, "risk": "high"},
]


def advice(rule_share: int, risk: str) -> str:
    if rule_share < 40:
        return "Keep with a person"
    if risk == "high":
        return "Draft only, a person approves"
    return "Automate" if rule_share >= 70 else "Assist: suggest, a person finishes"


def rank(tasks: list[dict]) -> list[dict]:
    out = []
    for t in tasks:
        hours = t["per_week"] * t["minutes"] / 60
        what = advice(t["rule_share"], t["risk"])
        saved = 0.0 if what == "Keep with a person" else hours * t["rule_share"] / 100
        out.append(t | {"hours": round(hours, 1), "saved": round(saved, 1), "advice": what})
    return sorted(out, key=lambda t: -t["saved"])
