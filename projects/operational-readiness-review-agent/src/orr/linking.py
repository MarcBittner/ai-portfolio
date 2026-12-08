"""Postmortem to readiness-gap linking. Text only: the hand-labelled tags on each postmortem are never read here, only by the eval."""

from __future__ import annotations

from functools import lru_cache

from orr import checks
from orr.bm25 import BM25
from orr.data import CHECK_FIX, POSTMORTEMS, SERVICES

GAP_QUERY = {
    "OBS2": "no tenant label dashboards per-tenant find offending tenant",
    "OBS3": "traces stopped at service boundary trace context slow dependency",
    "OBS5": "no service level indicator SLI customer-facing error ratio",
    "OBS6": "no annotation config push change events not on dashboards",
    "ALT1": "no page customer-visible failures alerts watched host causes CPU customer-facing error ratio",
    "ALT2": "no burn-rate alert service level indicator customers reported the outage",
    "ALT4": "alert fired so often without action ignored acknowledged alert fatigue noise paged without action",
    "RUN2": "runbook had no rollback or escalation section",
    "RUN3": "runbook last exercised more than a year ago outdated tooling drilled",
    "CAP1": "no headroom peak utilisation above 80 percent absorb the shift",
    "CAP2": "load test predated capacity model had not been tested under load",
    "CAP4": "no per-tenant quota noisy neighbour tenant burst",
    "DEG2": "no circuit breaker dependency kept retrying contained it",
    "DEG3": "no load shedding every tenant timeouts saturated connection ceiling",
    "DEG4": "no isolation between tenants noisy neighbour starved the others bulkheads",
    "DEG5": "never exercised in a game day failure path failure injection",
    "DEG6": "no canary no automatic rollback reverted manually bad release",
}
MIN_SCORE = 4.5


@lru_cache(maxsize=1)
def _index() -> BM25:
    return BM25([f"{p['title']} {p['text']}" for p in POSTMORTEMS])


def links_for(check_id: str) -> list[dict]:
    q = GAP_QUERY.get(check_id)
    if not q:
        return []
    out = []
    for i, score in _index().top(q, k=4):
        if score >= MIN_SCORE:
            p = POSTMORTEMS[i]
            out.append({"id": p["id"], "title": p["title"], "date": p["date"], "services": p["services"], "score": score,
                        "open_actions": [a for a, st in p["actions"] if st == "open"]})
    return out


@lru_cache(maxsize=1)
def patterns() -> list[dict]:
    rows = []
    for cid, fix in CHECK_FIX.items():
        ls = links_for(cid)
        svcs = sorted({x for p in ls for x in p["services"]})
        failing = [sid for sid in SERVICES if any(i["id"] == cid and i["status"] in ("fail", "partial") for i in checks.review(sid)["items"])]
        rows.append({"check": cid, "title": checks.TITLE[cid], "area": checks.AREA_OF[cid], "postmortems": [p["id"] for p in ls],
                     "incident_services": svcs, "still_failing": failing, "open_actions": sum(len(p["open_actions"]) for p in ls),
                     "repeat": len(ls) >= 2 and len(svcs) >= 2, "systemic_fix": fix})
    return sorted(rows, key=lambda r: (-r["repeat"], -len(r["postmortems"]), -len(r["still_failing"]), r["check"]))


def link_quality() -> dict:
    tp = fp = fn = 0
    for cid in GAP_QUERY:
        got = {p["id"] for p in links_for(cid)}
        want = {p["id"] for p in POSTMORTEMS if cid in p["tags"]}
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
    return {"precision": tp / (tp + fp) if tp + fp else 1.0, "recall": tp / (tp + fn) if tp + fn else 1.0, "tp": tp, "fp": fp, "fn": fn}


def maturity() -> dict:
    reviews = {sid: checks.review(sid) for sid in SERVICES}
    return {"by_area": {a: round(sum(r["areas"][a] for r in reviews.values()) / len(reviews)) for a in checks.AREAS},
            "by_service": {sid: {"overall": r["overall"], "verdict": r["verdict"]} for sid, r in reviews.items()},
            "repeat_patterns": [p for p in patterns() if p["repeat"]]}
