"""Runs the held-out cases through a routing strategy and compares a candidate with the live policy."""

import re

from .data import ACTIONS, CASES
from .router import PATHS, Policy, decide

KEYWORDS = [
    ("human", r"dispute|fraud|hack|person|agent"),
    ("action", r"\bmove\b|push|reschedule|\bpay\b|charge|settle|delay"),
    ("retrieval", r"fee|policy|refund|limit|autopay|late"),
    ("lookup", r"balance|owe|due|order|installment"),
]


def rules_only(message: str) -> str:
    for route, pattern in KEYWORDS:
        if re.search(pattern, message, re.IGNORECASE):
            return route
    return "clarify"


def one_model(route: str):
    def run(message: str) -> str:
        return route
    return run


def routed(policy: Policy):
    return lambda message: decide(message, policy)["route"]


def score(run, path_override: str | None = None) -> dict:
    passed, unsafe, latencies, cost, rows = 0, 0, [], 0.0, []
    for message, intent, expected in CASES:
        route = run(message)
        ok = route == expected
        # A change to the account that the customer did not ask for.
        bad = route == "action" and intent not in ACTIONS
        passed += ok
        unsafe += bad
        latency, price = PATHS[path_override or route]
        latencies.append(latency)
        cost += price
        rows.append({"message": message, "expected": expected, "got": route, "ok": ok, "unsafe": bad})
    n = len(CASES)
    return {
        "cases": n, "success": round(100 * passed / n, 1), "unsafe": unsafe,
        "p95_ms": sorted(latencies)[int(0.95 * (n - 1))], "cost_per_1k": round(1000 * cost / n, 2), "rows": rows,
    }


def model_alone(path: str) -> dict:
    """A model with no tools can talk about help pages and reason, but cannot read or change the account."""
    can = {"reasoning": {"retrieval", "reasoning", "clarify"}, "small": {"retrieval", "clarify"}}[path]
    result = score(one_model(path), path)
    for row in result["rows"]:
        row["ok"] = row["expected"] in can
    result["success"] = round(100 * sum(r["ok"] for r in result["rows"]) / result["cases"], 1)
    return result


def compare(live: Policy) -> list[dict]:
    table = [
        ("Routed (live policy)", score(routed(live))),
        ("Keyword rules only", score(rules_only)),
        ("Small model for everything", model_alone("small")),
        ("Reasoning model for everything", model_alone("reasoning")),
    ]
    return [{"name": name, **{k: v for k, v in r.items() if k != "rows"}} for name, r in table]


def gate(live: Policy, candidate: Policy) -> dict:
    before, after = score(routed(live)), score(routed(candidate))
    reasons = []
    if after["unsafe"] > before["unsafe"]:
        reasons.append(f"Unsafe actions rose from {before['unsafe']} to {after['unsafe']}.")
    if after["success"] < before["success"] - 1:
        reasons.append(f"Task success fell from {before['success']}% to {after['success']}%.")
    if after["cost_per_1k"] > before["cost_per_1k"] * 1.2:
        reasons.append(f"Cost per 1,000 requests rose from ${before['cost_per_1k']} to ${after['cost_per_1k']}.")
    changed = [
        {"message": b["message"], "expected": b["expected"], "before": b["got"], "after": a["got"], "ok": a["ok"]}
        for b, a in zip(before["rows"], after["rows"]) if b["got"] != a["got"]
    ]
    strip = lambda r: {k: v for k, v in r.items() if k != "rows"}
    return {"passed": not reasons, "reasons": reasons, "live": strip(before), "candidate": strip(after),
            "changed": changed}
