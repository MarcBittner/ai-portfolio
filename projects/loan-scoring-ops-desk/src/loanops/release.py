"""Promotion gate for the challenger model, scored on a held-out month."""
import numpy as np

from . import models, serving


def psi(a, b, bins=10):
    edges = np.quantile(a, np.linspace(0, 1, bins + 1))[1:-1]
    fa = np.bincount(np.searchsorted(edges, a), minlength=bins) / len(a)
    fb = np.bincount(np.searchsorted(edges, b), minlength=bins) / len(b)
    fa, fb = np.clip(fa, 1e-4, None), np.clip(fb, 1e-4, None)
    return float(((fb - fa) * np.log(fb / fa)).sum())


def gate(traffic_pct=10, replicas=2):
    people, x = models.table(3000, 23)
    y = models.labels(people, 23)
    rows = {}
    for name in (models.CHAMPION, models.CHALLENGER):
        p = models.score(name, x)
        ok = p < models.CUTOFF
        rows[name] = {"auc": round(models.auc(y, p), 3), "approved_pct": round(float(ok.mean() * 100), 1),
                      "default_pct": round(float(y[ok].mean() * 100), 1)}
    share = traffic_pct / 100
    # Canary requests share the replicas, so the blended service time drives the queue.
    blended = (1 - share) * models.SERVICE_MS[models.CHAMPION] + share * models.SERVICE_MS[models.CHALLENGER]
    p99 = round(float(np.percentile(serving.latencies(serving.BASE_PER_SEC, replicas, blended), 99)))
    old, new = rows[models.CHAMPION], rows[models.CHALLENGER]
    drift = round(psi(models.score(models.CHAMPION, x), models.score(models.CHALLENGER, x)), 3)
    checks = [
        {"check": "Ranks risk at least as well (AUC)", "value": f"{new['auc']} vs {old['auc']}",
         "pass": new["auc"] >= old["auc"] - 0.002},
        {"check": "Default rate among approved not up by more than 0.5 points",
         "value": f"{new['default_pct']}% vs {old['default_pct']}%", "pass": new["default_pct"] <= old["default_pct"] + 0.5},
        {"check": "Score distribution shift (PSI) under 0.2", "value": str(drift), "pass": drift < 0.2},
        {"check": f"p99 latency under {serving.SLO['p99_ms']:.0f} ms at {traffic_pct}% of traffic",
         "value": f"{p99} ms", "pass": p99 <= serving.SLO["p99_ms"]},
    ]
    return {"traffic_pct": traffic_pct, "replicas": replicas, "models": rows, "checks": checks,
            "promote": all(c["pass"] for c in checks)}
