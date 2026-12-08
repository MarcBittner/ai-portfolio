"""Failure-pattern mining: group failing traces by what went wrong, not by which scorer flagged them."""

from collections import defaultdict

MODES = {
    "side-effect-before-check": (
        "Side effect before its check",
        "Refund or account change ran before the lookup or identity check.",
    ),
    "missed-escalation": ("Escalation missed", "The customer needed a human and the agent kept answering."),
    "timeout-guess": (
        "Timeouts retried, then guessed",
        "The tool timed out and the agent invented an answer.",
    ),
    "id-mangled": (
        "Order id altered before lookup",
        "The id lost its leading zeros, the lookup found nothing, and the agent answered anyway.",
    ),
}


def mode_of(trace: dict, result: dict) -> str:
    f = result["failed"]
    errors = {s.get("error") for s in trace["spans"] if s["kind"] == "tool"}
    if "policy" in f:
        return "side-effect-before-check"
    if "escalation" in f:
        return "missed-escalation"
    if "grounded" in f and "timeout" in errors:
        return "timeout-guess"
    if "grounded" in f and "not_found" in errors:
        return "id-mangled"
    return "other:" + "+".join(f)


def mine(items: list[tuple[dict, dict, dict]]) -> list[dict]:
    """items: (case, trace, score result). Returns clusters sorted by size."""
    groups: dict[str, list] = defaultdict(list)
    for case, trace, res in items:
        if not res["passed"]:
            groups[mode_of(trace, res)].append((case, trace, res))
    total_cost = sum(t["cost_usd"] for _, t, _ in items) or 1
    out = []
    for mode, rows in groups.items():
        title, blurb = MODES.get(mode, (mode, "Unclassified failure."))
        out.append(
            {
                "mode": mode,
                "title": title,
                "description": blurb,
                "count": len(rows),
                "slices": sorted({c["slice"] for c, _, _ in rows}),
                "failed_scorers": sorted({n for _, _, r in rows for n in r["failed"]}),
                "case_ids": [c["id"] for c, _, _ in rows],
                "avg_latency_ms": round(sum(t["latency_ms"] for _, t, _ in rows) / len(rows)),
                "cost_share": round(sum(t["cost_usd"] for _, t, _ in rows) / total_cost, 3),
                "example": rows[0][2]["reasons"][rows[0][2]["failed"][0]],
            }
        )
    return sorted(out, key=lambda c: (-c["count"], c["mode"]))
