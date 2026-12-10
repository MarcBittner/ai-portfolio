"""Reads only the slow traces and says where the time went, down to the span and the platform object behind it."""

from __future__ import annotations

from . import adserver, slo

CAUSES = {
    "cache_miss": "Audience lookups miss the cache and go to the segment store",
    "bidder_wait": "The request waits on one slow demand partner",
    "rule_scan": "Campaign selection evaluates every line item",
    "cpu_throttle": "The pod is out of CPU quota, so the request is not running",
}
FIXES = {
    "warm_cache": "Add a PodDisruptionBudget and warm a cache replica before it takes traffic",
    "cap_bidder_wait": "Cap the bidder wait at 60 ms and run the auction on the bids in hand",
    "index_rules": "Index line items by country and device",
    "lift_cpu_limit": "Remove the CPU limit (keep the request) and set GOMAXPROCS from the request",
}
FIX_FOR = {"cache_miss": "warm_cache", "bidder_wait": "cap_bidder_wait", "rule_scan": "index_rules", "cpu_throttle": "lift_cpu_limit"}
KIND_FOR = {"cache_miss": "cache", "bidder_wait": "bidders", "rule_scan": "rules", "cpu_throttle": "gap"}
NORMAL_MS = {"cache": adserver.MS_CACHE_HIT * 1.05, "bidders": 40.0, "rules": 6.0, "gap": 0.0}


def breakdown(trace: dict) -> dict[str, float]:
    """Time above normal, per cause."""
    parts = dict.fromkeys(CAUSES, 0.0)
    for s in trace["spans"]:
        for cause, kind in KIND_FOR.items():
            if s["kind"] == kind:
                parts[cause] += max(0.0, s["ms"] - NORMAL_MS[kind])
    return parts


def attribute(traces: list[dict]) -> dict | None:
    slow = [t for t in traces if t["ms"] > slo.THRESHOLD_MS]
    if not slow:
        return None
    totals = {k: sum(breakdown(t)[k] for t in slow) for k in CAUSES}
    cause = max(totals, key=totals.get)
    worst = max(slow, key=lambda t: breakdown(t)[cause])
    culprit = next(s for s in worst["spans"] if s["kind"] == KIND_FOR[cause])
    return {"cause": cause, "text": CAUSES[cause], "share": round(totals[cause] / sum(t["ms"] for t in slow), 2),
            "trace_id": worst["trace_id"], "span_id": culprit["id"], "fix": FIX_FOR[cause]}


def evidence(sc: adserver.Scenario, trace: dict, found: dict) -> dict:
    """What a platform engineer would look at next for this cause."""
    span = next(s for s in trace["spans"] if s["id"] == found["span_id"])
    cause = found["cause"]
    if cause == "cache_miss":
        replay = adserver.cold_replay(40 * adserver.REQUESTS_PER_TRACE)
        hits = sum(h for _, h in replay)
        return {"title": "Audience cache, replayed from the restart", "lines": [
            f"hit ratio over the first {len(replay):,} requests after restart: {hits / len(replay):.0%} (normally 100% for this key space)",
            f"device {span['device']}: miss → segment store read {adserver.MS_STORE_READ:.0f} ms",
            "kubectl get events (simulated):",
            "  Normal   Evicted   pod/audience-cache-1   node ng-general-7 drained for AMI upgrade",
            "  Normal   Started   pod/audience-cache-1   empty cache, readiness passed immediately",
            "kubectl get pdb -n ad-serving (simulated): No resources found"]}
    if cause == "bidder_wait":
        rows = [f"  {b['partner']}: {b['ms']:6.1f} ms  bid ${b['cpm']:.2f} CPM" for b in sorted(span["bids"], key=lambda b: -b["ms"])]
        return {"title": "Bidder fan-out for this request", "lines": [
            f"the request waits for the slowest of {len(span['bids'])} partners, up to {adserver.BIDDER_WAIT_MS:.0f} ms", *rows,
            f"winner: {span['winner']} at ${span['price']:.2f} (floor ${span['floor']:.2f})"]}
    if cause == "rule_scan":
        indexed = len(adserver.targeting_index().get((trace["country"], trace["device"]), ()))
        return {"title": "Campaign selection for this request", "lines": [
            f"line items evaluated: {span['evaluated']:,} of {adserver.LINE_ITEMS_N:,}",
            f"line items that can match {trace['country']} / {trace['device']}: {indexed:,}",
            f"winning line item: {span['line_item']} (same with or without the index)",
            "config diff (simulated): targeting.index_by: [country, device] → []"]}
    return {"title": "Where the missing time went", "lines": [
        f"spans add up to {trace['ms'] - span['ms']:.0f} ms; the request took {trace['ms']:.0f} ms",
        f"{span['ms']:.0f} ms is covered by no span: the process was not running",
        sc.host_note + " (simulated)",
        f"CFS period is {adserver.CFS_PERIOD_MS:.0f} ms: a throttled pod waits for the next one"]}
