"""Synthetic exchange telemetry: one scenario = 90 one-minute points plus events, logs and a Terraform plan."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

MINUTES = 90
OBJECTIVE_P99_MS = 40.0
CLASSES = ["bad_deploy", "saturation", "dependency_failure", "config_drift", "noisy_alert", "false_alarm", "unknown_slowdown"]
SEED_COUNT = 5

CLASS_TITLES = {
    "bad_deploy": "Order latency after a release",
    "saturation": "WebSocket edge saturated during a high-volume event",
    "dependency_failure": "Settlement gateway timing out",
    "config_drift": "Autoscaler capped by a manual change",
    "noisy_alert": "Latency alert flapping all afternoon",
    "false_alarm": "Synthetic probe failed during maintenance",
    "unknown_slowdown": "Unexplained latency rise with no matching signal",
}


@dataclass
class Scenario:
    id: str
    cls: str
    seed: int
    title: str
    alert: dict
    series: dict[str, list[float]]
    events: list[dict]
    logs: list[dict]
    tf_plan: list[str]
    alert_history: list[int] = field(default_factory=list)
    ta: int = 0


def _baseline(rng: random.Random) -> dict[str, list[float]]:
    def g(mu: float, sd: float, lo: float = 0.0) -> list[float]:
        return [max(lo, rng.gauss(mu, sd)) for _ in range(MINUTES)]

    p99 = g(18, 1.4, 5)
    return {
        "p99_ms": p99,
        "p99_old": list(p99),
        "p99_new": list(p99),
        "err_pct": g(0.02, 0.008),
        "cpu_pct": g(45, 3.5),
        "ws_conn_pct": g(55, 3.5),
        "kafka_lag": g(200, 40),
        "dep_err_pct": g(0.1, 0.04),
        "dep_p99_ms": g(60, 6, 10),
        "probe_err_pct": [0.0] * MINUTES,
        "replicas": [12.0] * MINUTES,
        "hpa_max": [24.0] * MINUTES,
    }


def _ramp(vals: list[float], start: int, end: int, target: float, rng: random.Random) -> None:
    for t in range(start, min(end, MINUTES)):
        frac = min(1.0, (t - start + 1) / 3)
        vals[t] = vals[t] + (target - vals[t]) * frac + rng.gauss(0, abs(target) * 0.012)


def build(cls: str, seed: int) -> Scenario:
    rng = random.Random(f"{cls}:{seed}")
    s = _baseline(rng)
    ta = rng.randint(66, 74)
    onset = ta - rng.randint(5, 8)
    m = rng.uniform(0.85, 1.25)
    events: list[dict] = [{"t": 3, "type": "deploy", "service": "risk-service", "version": "r118", "note": "routine release, 60 min before the window of interest"}]
    logs: list[dict] = []
    tf: list[str] = []
    history: list[int] = []
    title = CLASS_TITLES[cls]
    alert = {"name": "OrderLatencyP99High", "metric": "p99_ms", "threshold": OBJECTIVE_P99_MS}

    if cls == "bad_deploy":
        ver = f"m{rng.randint(400, 480)}"
        events.append({"t": onset - rng.randint(2, 4), "type": "deploy", "service": "matching-engine", "version": ver, "note": "full rollout, no canary gate"})
        _ramp(s["p99_new"], onset, ta + 6, 50 * m, rng)
        _ramp(s["p99_ms"], onset, ta + 6, 46 * m, rng)
        _ramp(s["err_pct"], onset, ta + 6, 0.35 * m, rng)
        _ramp(s["cpu_pct"], onset, ta + 6, 62, rng)
        _ramp(s["dep_p99_ms"], onset, ta + 6, 85, rng)
        logs += [{"t": onset + 1, "level": "WARN", "text": f"matching-engine {ver}: order book rebuild exceeded budget (gc pause 38 ms)"} for _ in range(3)]
        alert["fired_at"] = ta
        history = [ta]
    elif cls == "saturation":
        _ramp(s["ws_conn_pct"], onset, ta + 6, rng.uniform(92, 98), rng)
        _ramp(s["cpu_pct"], onset, ta + 6, 91, rng)
        _ramp(s["kafka_lag"], onset, ta + 6, 4200 * m, rng)
        _ramp(s["p99_ms"], onset + 1, ta + 6, 44 * m, rng)
        _ramp(s["err_pct"], onset + 1, ta + 6, 0.12 * m, rng)
        for k in ("p99_old", "p99_new"):
            s[k] = list(s["p99_ms"])
        events.append({"t": onset - 4, "type": "traffic", "service": "ws-edge", "note": "high-volume event starting"})
        logs += [{"t": onset + 2, "level": "WARN", "text": "ws-edge: connection limit reached, refusing new sessions"} for _ in range(4)]
        alert["fired_at"] = ta
        history = [ta]
    elif cls == "dependency_failure":
        _ramp(s["dep_err_pct"], onset, ta + 6, 35 * m, rng)
        _ramp(s["dep_p99_ms"], onset, ta + 6, 2400 * m, rng)
        _ramp(s["p99_ms"], onset, ta + 6, 52 * m, rng)
        _ramp(s["err_pct"], onset, ta + 6, 0.8 * m, rng)
        for k in ("p99_old", "p99_new"):
            s[k] = list(s["p99_ms"])
        logs += [{"t": onset + 1, "level": "ERROR", "text": "settlement-gateway: upstream timeout after 2000 ms"} for _ in range(rng.randint(6, 10))]
        alert["fired_at"] = ta
        history = [ta]
    elif cls == "config_drift":
        events.append({"t": onset - 6, "type": "manual_change", "service": "matching-engine", "note": "kubectl edit hpa (not through Terraform)"})
        for t in range(onset - 6, MINUTES):
            s["hpa_max"][t] = 6.0
            s["replicas"][t] = 6.0
        _ramp(s["cpu_pct"], onset, ta + 6, 93, rng)
        _ramp(s["p99_ms"], onset, ta + 6, 43 * m, rng)
        _ramp(s["err_pct"], onset + 1, ta + 6, 0.06 * m, rng)
        for k in ("p99_old", "p99_new"):
            s[k] = list(s["p99_ms"])
        tf = [
            "~ kubernetes_horizontal_pod_autoscaler_v2.matching_engine",
            "    ~ spec.max_replicas: 6 -> 24",
            "    ~ spec.min_replicas: 6 -> 12",
            "Plan: 0 to add, 1 to change, 0 to destroy.",
        ]
        logs += [{"t": onset + 3, "level": "WARN", "text": "hpa matching-engine: desired 14 replicas, capped at maxReplicas=6"} for _ in range(3)]
        alert["fired_at"] = ta
        history = [ta]
    elif cls == "noisy_alert":
        alert["threshold"] = 25.0
        history = sorted({rng.randint(6, ta) for _ in range(9)} | {ta})
        for t in history:
            s["p99_ms"][t] = rng.uniform(25.5, 29)
        s["p99_old"], s["p99_new"] = list(s["p99_ms"]), list(s["p99_ms"])
        alert["fired_at"] = ta
    elif cls == "unknown_slowdown":
        _ramp(s["p99_ms"], onset, ta + 6, 31 * m, rng)
        s["p99_old"], s["p99_new"] = list(s["p99_ms"]), list(s["p99_ms"])
        alert["fired_at"] = ta
        history = [ta]
    else:
        alert = {"name": "SyntheticProbeFailing", "metric": "probe_err_pct", "threshold": 5.0, "fired_at": ta}
        events.append({"t": ta - 2, "type": "maintenance", "service": "ws-edge", "duration_min": 8, "note": "certificate rotation, planned"})
        for t in (ta - 1, ta, ta + 1):
            s["probe_err_pct"][t] = 100.0
        history = [ta]
        logs += [{"t": ta, "level": "INFO", "text": "ws-edge: draining for certificate rotation"}]

    series = {k: [round(v, 3) for v in vals] for k, vals in s.items()}
    return Scenario(f"{cls}-{seed}", cls, seed, title, alert, series, sorted(events, key=lambda e: e["t"]), logs, tf, history, ta)


def all_scenarios() -> list[Scenario]:
    return [build(c, n) for c in CLASSES for n in range(1, SEED_COUNT + 1)]


GUIDED = ["bad_deploy-1", "dependency_failure-1", "false_alarm-1"]


def get(sid: str) -> Scenario:
    cls, _, n = sid.rpartition("-")
    if cls not in CLASSES or not n.isdigit() or not 1 <= int(n) <= SEED_COUNT:
        raise KeyError(sid)
    return build(cls, int(n))
