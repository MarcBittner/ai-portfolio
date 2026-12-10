"""Tries a proposed fix on the slow request. It passes only if the answer holds and the request gets back inside the SLO."""

from __future__ import annotations

from . import adserver, slo

CAPPED_WAIT_MS = 60.0
REVENUE_KEPT_MIN = 0.97
REVENUE_SAMPLE = 200

CHANGES = {
    "warm_cache": """apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {name: audience-cache, namespace: ad-serving}
spec:
  maxUnavailable: 1
  selector: {matchLabels: {app: audience-cache}}
---
# audience-cache StatefulSet: a new replica copies a peer's snapshot before it reports ready
readinessProbe:
  exec: {command: ["cachectl", "synced", "--min-keys", "18000"]}""",
    "cap_bidder_wait": """# ad-decision ConfigMap
bidders:
  wait_ms: 60        # was 250
  late_bids: drop    # counted in bidder_late_total{partner}""",
    "index_rules": """# campaign config
targeting:
  index_by: [country, device]   # was []""",
    "lift_cpu_limit": """# terraform: helm_release.ad_decision values
resources:
  requests: {cpu: "1", memory: 512Mi}
  limits:   {memory: 512Mi}      # cpu limit removed
env:
  - name: GOMAXPROCS
    valueFrom: {resourceFieldRef: {resource: requests.cpu}}""",
}


def _span(trace: dict, kind: str) -> dict | None:
    return next((s for s in trace["spans"] if s["kind"] == kind), None)


def revenue_kept(sc: adserver.Scenario, wait_ms: float) -> tuple[float, int]:
    """Revenue and fill with a shorter bidder wait, as a share of today's, over a sample of the same traffic."""
    before = after = 0.0
    lost_fills = 0
    for seed in range(REVENUE_SAMPLE):
        bids = _span(adserver.request(sc, seed), "bidders")
        _, full = adserver.auction(bids["bids"], bids["floor"], adserver.BIDDER_WAIT_MS)
        winner, capped = adserver.auction(bids["bids"], bids["floor"], wait_ms)
        before += full
        after += capped
        lost_fills += winner is None and full > 0
    return (after / before if before else 1.0), lost_fills


def try_fix(sc: adserver.Scenario, trace: dict, fix: str) -> dict:
    before = trace["ms"]
    if fix == "warm_cache":
        span = _span(trace, "cache")
        if span["hit"]:
            return _result(fix, before, before, True, ["This request hit the cache. Warming a replica changes nothing."])
        same = list(adserver.segments(span["device"])) == span["segments"]
        after = before - span["ms"] + adserver.MS_CACHE_HIT
        detail = [f"device {span['device']}: served from a warmed replica instead of the segment store",
                  f"segments {span['segments']}: {'identical' if same else 'DIFFERENT'}"]
        return _result(fix, before, after, same, detail)
    if fix == "cap_bidder_wait":
        span = _span(trace, "bidders")
        if span["ms"] <= CAPPED_WAIT_MS:
            return _result(fix, before, before, True, [f"Every partner answered within {CAPPED_WAIT_MS:.0f} ms. A cap changes nothing."])
        kept, lost = revenue_kept(sc, CAPPED_WAIT_MS)
        in_time = [b["ms"] for b in span["bids"] if b["ms"] <= CAPPED_WAIT_MS]
        after = before - span["ms"] + max(in_time, default=CAPPED_WAIT_MS)
        late = sorted({b["partner"] for b in span["bids"] if b["ms"] > CAPPED_WAIT_MS})
        detail = [f"late partners dropped: {', '.join(late)}",
                  f"revenue over {REVENUE_SAMPLE} replayed auctions: {kept:.1%} of today's (needs {REVENUE_KEPT_MIN:.0%})",
                  f"ad slots left unfilled: {lost}"]
        return _result(fix, before, after, kept >= REVENUE_KEPT_MIN, detail)
    if fix == "index_rules":
        span = _span(trace, "rules")
        if span["evaluated"] < adserver.LINE_ITEMS_N:
            return _result(fix, before, before, True, ["Campaign selection is already indexed for this request."])
        item, evaluated = adserver.select(trace["country"], trace["device"], indexed=True)
        same = (item.id if item else None) == span["line_item"]
        after = before - span["ms"] + 0.3 + evaluated * adserver.MS_PER_RULE
        detail = [f"line items evaluated: {span['evaluated']:,} → {evaluated:,}",
                  f"winning line item {span['line_item']} → {item.id if item else None}: {'identical' if same else 'DIFFERENT'}"]
        return _result(fix, before, after, same, detail)
    span = _span(trace, "gap")
    if span is None:
        return _result(fix, before, before, True, ["This pod is not throttled. Removing the limit only lets it take more of the node."])
    after = before - span["ms"]
    return _result(fix, before, after, True, ["Simulated: the same request on a pod with a 1 CPU request and no CPU limit."])


def _result(fix: str, before: float, after: float, same: bool, detail: list[str]) -> dict:
    passed = same and before > slo.THRESHOLD_MS and after <= slo.THRESHOLD_MS
    return {"passed": passed, "before_ms": round(before, 1), "after_ms": round(after, 1), "same_answer": same, "detail": detail,
            "change": CHANGES[fix],
            "verdict": ("Passes: the answer holds and the request is back under 100 ms." if passed
                        else "Rejected: the request does not get back under 100 ms with the answer intact.")}
