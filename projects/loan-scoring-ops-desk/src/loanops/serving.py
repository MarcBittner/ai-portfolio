"""One replayed hour of loan decisions: real features and model scores, latency from a FIFO queue simulation."""
import heapq

import numpy as np

from . import models

APPLICATIONS = 900
BASE_PER_SEC = 18.0
FEATURE_MS = 22.0
SLO = {"p99_ms": 300.0, "stale_pct": 1.0, "wrong_pct": 0.5}

INCIDENTS = {
    "normal": {"title": "A normal hour", "lag_min": 0.3, "traffic": 1.0, "model": models.CHAMPION},
    "stream_lag": {"title": "Mobile-money event stream falls 25 minutes behind", "lag_min": 25.0, "traffic": 1.0,
                   "model": models.CHAMPION},
    "partner_launch": {"title": "New partner launch: 4x the applications", "lag_min": 0.3, "traffic": 4.0,
                       "model": models.CHAMPION},
    "big_model": {"title": "The large v4 model goes to all traffic", "lag_min": 0.3, "traffic": 1.0,
                  "model": models.CHALLENGER},
}


def latencies(per_sec, replicas, service_ms, n=6000, seed=3):
    rng = np.random.default_rng(seed)
    arrive = np.cumsum(rng.exponential(1000 / per_sec, n))
    service = service_ms * rng.lognormal(-0.08, 0.4, n)
    free = [0.0] * replicas
    out = np.empty(n)
    for i, (a, s) in enumerate(zip(arrive, service)):
        start = max(a, heapq.heappop(free))
        heapq.heappush(free, start + s)
        out[i] = start + s - a + FEATURE_MS
    return out


def replay(incident="normal", replicas=2, stale_guard=False, champion_only=False):
    cfg = INCIDENTS[incident]
    name = models.CHAMPION if champion_only else cfg["model"]
    people, live = models.table(APPLICATIONS, 11, cfg["lag_min"])
    _, truth = models.table(APPLICATIONS, 11, 0.0)
    p_live, p_true = models.score(name, live), models.score(name, truth)
    approved, should = p_live < models.CUTOFF, p_true < models.CUTOFF
    stale = (live[:, :3] != truth[:, :3]).any(axis=1)
    # The guard holds any application for manual review when the stream is too old to trust.
    held = np.full(APPLICATIONS, stale_guard and cfg["lag_min"] > 5)
    wrong = (approved != should) & ~held
    lat = latencies(BASE_PER_SEC * cfg["traffic"], replicas, models.SERVICE_MS[name])
    measured = {
        "p99_ms": round(float(np.percentile(lat, 99))),
        "stale_pct": round(float((stale & ~held).mean() * 100), 1),
        "wrong_pct": round(float(wrong.mean() * 100), 1),
    }
    examples = [
        {"id": people[i]["id"], "market": people[i]["market"], "amount": people[i]["amount"],
         "failed_live": int(live[i, 2]), "failed_true": int(truth[i, 2]),
         "risk_live": round(float(p_live[i]), 2), "risk_true": round(float(p_true[i]), 2),
         "did": "approved" if approved[i] else "declined", "should": "approve" if should[i] else "decline"}
        for i in np.flatnonzero(wrong)[:8]
    ]
    by_market = []
    for m in sorted({p["market"] for p in people}):
        mask = np.array([p["market"] == m for p in people])
        by_market.append({"market": m, "applications": int(mask.sum()), "wrong": int(wrong[mask].sum()),
                          "held": int(held[mask].sum()), "approved_pct": round(float(approved[mask & ~held].mean() * 100))
                          if (mask & ~held).any() else 0})
    return {
        "incident": incident, "title": cfg["title"], "model": name, "replicas": replicas,
        "stale_guard": stale_guard, "lag_min": cfg["lag_min"], "per_sec": BASE_PER_SEC * cfg["traffic"],
        "applications": APPLICATIONS, "wrong": int(wrong.sum()),
        "bad_approvals": int((wrong & approved).sum()), "held": int(held.sum()), "measured": measured, "slo": SLO,
        "breached": [k for k, v in measured.items() if v > SLO[k]], "examples": examples, "by_market": by_market,
    }
