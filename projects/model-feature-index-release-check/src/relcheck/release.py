"""One release = model + feature view + search index. It is promoted or held as a whole."""

import hashlib
import json
from functools import lru_cache

from relcheck import capacity, features, index, model

LIMITS = {"gap": 0.05, "skew": 0.05, "recall": 0.90, "psi": 0.20}


@lru_cache(maxsize=32)
def fit(join: str, refresh_days: int) -> dict:
    """The offline number uses the training join; the live number uses what serving really reads."""
    w = model.train(*features.examples(join, 0, "train"))
    offline = model.auc(w, *features.examples(join, 0, "test"))
    served, ys = features.examples("as_of", refresh_days, "test")
    truth, _ = features.examples("as_of", 0, "test")
    moved = sum(any(abs(a - b) > 1.0 for a, b in zip(s, t, strict=True)) for s, t in zip(served, truth, strict=True))
    return {"w": w, "offline": offline, "live": model.auc(w, served, ys), "skew": moved / len(ys)}


def champion() -> dict:
    return fit("as_of", 7)


def check(join: str, refresh_days: int, rebuilt: bool, probes: int, peak_rps: int, cache_hit: float, max_replicas: int) -> dict:
    m, idx = fit(join, refresh_days), index.measure(rebuilt, probes)
    cap = capacity.plan(peak_rps, cache_hit, max_replicas, idx["scanned"])
    gap, floor = m["offline"] - m["live"], champion()["live"]

    def gate(name, ok, value, rule, fix):
        return {"name": name, "ok": bool(ok), "value": value, "rule": rule, "fix": "" if ok else fix}

    gates = [
        gate("Training data is point-in-time", gap <= LIMITS["gap"],
             f"offline AUC {m['offline']:.3f}, live AUC {m['live']:.3f}", "gap of 0.05 at most",
             "Join each label to the feature values as they stood on its date."),
        gate("Not worse than the model in use", m["live"] >= floor - 0.005,
             f"live AUC {m['live']:.3f}, in use {floor:.3f}", "live AUC at least equal",
             "Fix the join or refresh the online store more often."),
        gate("Online store matches training", m["skew"] <= LIMITS["skew"],
             f"{m['skew']:.1%} of rows differ", "5% of rows at most",
             "Refresh the online feature store more often."),
        gate("Search finds the right notes", idx["recall"] >= LIMITS["recall"],
             f"recall@5 {idx['recall']:.1%}, {idx['missing_docs']} notes not indexed", "recall@5 of 90% or more",
             "Rebuild the index, then probe more lists."),
        gate("Latency at peak", cap["ok"],
             "queue grows without end" if cap["p95_ms"] is None else f"p95 {cap['p95_ms']} ms on {cap['replicas']} replicas",
             f"p95 {cap['limit_ms']} ms at most", "Allow more replicas or cache more answers."),
    ]
    settings = {"join": join, "refresh_days": refresh_days, "rebuilt": rebuilt, "probes": probes,
                "peak_rps": peak_rps, "cache_hit": cache_hit, "max_replicas": max_replicas}
    return {
        "settings": settings,
        "gates": gates,
        "promote": all(g["ok"] for g in gates),
        "usd_month": cap["usd_month"],
        "weights": dict(zip(features.NAMES, (round(v, 2) for v in m["w"]), strict=False)),
        "lineage": hashlib.sha256(json.dumps([settings, m["w"]], sort_keys=True).encode()).hexdigest()[:10],
    }


def monitor(join: str, refresh_days: int, market: str) -> dict:
    """Score a later month with the promoted model and compare inputs and accuracy."""
    shift = 1.4 if market == "shifted" else 0.0
    m = fit(join, refresh_days)
    base, _ = features.examples("as_of", refresh_days, "test")
    now, ys = features.examples("as_of", refresh_days, "test", shift, seed=8)
    drift = {n: round(model.psi([r[i] for r in base], [r[i] for r in now]), 3) for i, n in enumerate(features.NAMES)}
    mean = sum(model.score(m["w"], x) for x in now) / len(now)
    actual = sum(ys) / len(ys)
    worst = max(drift, key=drift.get)
    return {"psi": drift, "worst": worst, "alarm": drift[worst] > LIMITS["psi"],
            "predicted": round(mean, 3), "actual": round(actual, 3), "auc": round(model.auc(m["w"], now, ys), 3)}
