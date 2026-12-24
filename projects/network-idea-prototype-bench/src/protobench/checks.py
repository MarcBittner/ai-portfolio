"""Acceptance checks: rows a product owner says must or must not be listed, written before any draft."""

from __future__ import annotations

from .engine import facts, rows_for
from .spec import Spec

SAMPLES = [
    {
        "key": "transfer",
        "label": "AI transfer window",
        "need": "Which enterprise circuits cannot move 20 TB of AI training data in an 8 hour night window?",
        "examples": [
            {"id": "CKT-104", "listed": True, "why": "1 Gbps link: 20 TB takes days"},
            {"id": "CKT-103", "listed": True, "why": "10 Gbps, but 80% busy at peak"},
            {"id": "CKT-101", "listed": False, "why": "100 Gbps finishes in under an hour"},
            {"id": "CKT-204", "listed": False, "why": "slow, but not an enterprise customer"},
        ],
    },
    {
        "key": "diversity",
        "label": "One conduit cut",
        "need": "Which government sites would lose cloud access if one fiber conduit were cut?",
        "examples": [
            {"id": "CKT-201", "listed": True, "why": "two fibres that share one conduit"},
            {"id": "CKT-203", "listed": True, "why": "one fibre only"},
            {"id": "CKT-202", "listed": False, "why": "two conduits to two hubs"},
            {"id": "CKT-102", "listed": False, "why": "exposed, but not a government site"},
        ],
    },
    {
        "key": "latency",
        "label": "Far from the cloud",
        "need": "Which community sites are more than 3 ms round trip from the nearest cloud on-ramp?",
        "examples": [
            {"id": "CKT-303", "listed": True, "why": "over 400 km of lateral fibre"},
            {"id": "CKT-301", "listed": True, "why": "310 km from its hub"},
            {"id": "CKT-302", "listed": False, "why": "20 km from a hub near an on-ramp"},
        ],
    },
    {
        "key": "encryption",
        "label": "Unencrypted government",
        "need": "Which government circuits are not encrypted?",
        "examples": [
            {"id": "CKT-203", "listed": True, "why": "no link encryption on record"},
            {"id": "CKT-205", "listed": True, "why": "no link encryption on record"},
            {"id": "CKT-202", "listed": False, "why": "encrypted"},
            {"id": "CKT-107", "listed": False, "why": "unencrypted, but an enterprise customer"},
        ],
    },
]


def run(spec: Spec, examples: list[dict]) -> dict:
    rows = rows_for(spec)
    listed = {r["id"] for r in rows}
    results = [{**e, "passed": (e["id"] in listed) == e["listed"]} for e in examples]
    both = {e["listed"] for e in examples} == {True, False}
    return {
        "rows": rows,
        "total": len(facts()),
        "checks": results,
        "ready": both and all(r["passed"] for r in results),
        "blocked_because": (
            "" if both and all(r["passed"] for r in results)
            else "Add at least one circuit that must be listed and one that must not." if not both
            else f"{sum(not r['passed'] for r in results)} acceptance check(s) fail."
        ),
    }
