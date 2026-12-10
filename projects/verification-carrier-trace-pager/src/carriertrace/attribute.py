"""Find the failing hop from the traces, then decide which fix is allowed. No model involved."""

from __future__ import annotations

from collections import Counter

from . import sim

FIXES = {
    "failover": "Route that carrier's lookups to the backup data source",
    "rollback": "Roll back risk-score to the previous release",
    "fix_egress": "Move outbound traffic off the exhausted NAT gateway",
    "ticket": "Open a ticket with the carrier, no page",
    "watch": "Do nothing, keep watching",
    "escalate": "Hand to a person with the traces attached",
}


def origin(trace: dict) -> dict | None:
    """The span where the trouble started: the deepest failed span, else the slowest leaf."""
    spans = trace["spans"]
    parents = {s["parent_id"] for s in spans}
    failed = {s["span_id"] for s in spans if s["status"] == "error"}
    deepest = [s for s in spans if s["span_id"] in failed and not any(c["parent_id"] == s["span_id"] and c["span_id"] in failed for c in spans)]
    if deepest:
        return deepest[0]
    leaves = [s for s in spans if s["span_id"] not in parents]
    return max(leaves, key=lambda s: s["duration_ms"]) if trace["bad"] and leaves else None


def hop_of(span: dict) -> str:
    return {"nat-egress": "egress", "risk-score": "risk-score"}.get(span["service"], "carrier" if span["service"] in sim.CARRIERS else span["service"])


def attribute(traces: list[dict]) -> dict:
    bad = [(t, o) for t in traces if t["bad"] and (o := origin(t))]
    if not bad:
        return {"hop": None, "carrier": None, "share": 0.0, "by_origin": [], "examples": []}
    counts = Counter((hop_of(o), t["carrier"]) for t, o in bad)
    hops = Counter(hop_of(o) for _, o in bad)
    hop, n = hops.most_common(1)[0]
    carriers = Counter(t["carrier"] for t, o in bad if hop_of(o) == hop)
    carrier, top = carriers.most_common(1)[0]
    if top / n < 0.8:
        carrier = None
    match = [t for t, o in bad if hop_of(o) == hop and carrier in (None, t["carrier"])]
    return {"hop": hop, "carrier": carrier, "share": round(len(match) / len(bad), 2), "bad_traces": len(bad),
            "by_origin": [{"hop": h, "carrier": c, "count": k} for (h, c), k in counts.most_common(6)],
            "examples": [t["trace_id"] for t in match[:3]]}


def verdict(decision: str, found: dict) -> dict:
    hop, carrier = found["hop"], found["carrier"]
    if decision == "quiet":
        return {"fix": "watch", "why": "The error budget is not being spent fast enough to act."}
    if found["share"] < 0.6:
        return {"fix": "escalate", "why": "No single hop explains most of the bad requests."}
    name = sim.CARRIERS.get(carrier, "all carriers")
    if hop == "carrier" and carrier:
        fix = "failover" if decision == "page" else "ticket"
        return {"fix": fix, "why": f"{found['share']:.0%} of bad traces start inside the call to {name}."}
    if hop == "risk-score":
        return {"fix": "rollback", "why": f"{found['share']:.0%} of bad traces start in our own risk-score service."}
    if hop == "egress":
        return {"fix": "fix_egress", "why": f"{found['share']:.0%} of bad traces fail before any carrier is reached."}
    return {"fix": "escalate", "why": "The failing hop has no safe automatic fix."}


def gate(action: str, decision: str, found: dict) -> tuple[bool, str]:
    right = verdict(decision, found)
    if action == right["fix"]:
        return True, right["why"]
    if action == "failover" and found["hop"] != "carrier":
        return False, f"Refused: failing over a carrier would not help. {right['why']}"
    return False, f"Refused: the traces point to a different fix. {right['why']}"
