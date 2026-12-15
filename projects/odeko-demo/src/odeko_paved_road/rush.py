"""Synthetic cafe-opening rush replayed against a service, read from the generated repo files.

HPA bounds come from k8s/hpa.yaml and the SLO from slo.yaml, so regenerating with a new HPA
maximum changes the result. Simulated: no cluster, no traffic.
"""

from __future__ import annotations

import math

import yaml

from odeko_paved_road import slo

MINUTES = 180
BASE_RPS = 20
POD_READY_LAG = 2
TARGET_UTIL = 0.7


def _doc(files: dict[str, str], path: str, kind: str) -> dict:
    for d in yaml.safe_load_all(files[path]):
        if isinstance(d, dict) and d.get("kind") == kind:
            return d
    raise KeyError(f"{kind} not found in {path}")


def load_at(minute: int, peak: float) -> float:
    bell = math.exp(-(((minute - 100) / 35) ** 2))
    load = BASE_RPS + (peak - BASE_RPS) * bell
    if 62 <= minute < 65:
        load *= 1.5
    return load


def replay(files: dict[str, str]) -> dict:
    hpa = _doc(files, "k8s/hpa.yaml", "HorizontalPodAutoscaler")["spec"]
    cfg = yaml.safe_load(files["slo.yaml"])
    lo, hi = int(hpa["minReplicas"]), int(hpa["maxReplicas"])
    peak, pod_rps = float(cfg["peak_rps"]), float(cfg["pod_rps"])
    objective = float(cfg["objective_pct"])

    loads = [load_at(m, peak) for m in range(MINUTES)]
    pods, series, rows = lo, [], []
    for m, load in enumerate(loads):
        seen = loads[max(0, m - POD_READY_LAG)]
        desired = math.ceil(seen / (pod_rps * TARGET_UTIL))
        pods = max(lo, min(hi, desired))
        cap = pods * pod_rps
        err = max(0.0, load - cap) * 60
        series.append((load * 60, err))
        rows.append({"minute": m, "load_rps": round(load, 1), "pods": pods,
                     "error_ratio": round(err / (load * 60), 4)})
    ratio = slo.error_ratio(series)
    burn = slo.burn_rate(series, objective)
    return {
        "service": cfg["service"], "simulated": True,
        "hpa_min": lo, "hpa_max": hi, "peak_rps": peak, "objective_pct": objective,
        "budget_ratio": slo.budget(objective), "error_ratio": round(ratio, 6),
        "burn_rate": round(burn, 2), "paged": burn > 1,
        "peak_pods": max(r["pods"] for r in rows),
        "chart": rows[::5],
    }
