"""Staged rollout with SLO gates. Code evaluates every gate and rolls back on the first breach.

Per-stage canary metrics are synthetic: a seeded regression curve plus noise that shrinks with sample count."""

from __future__ import annotations

import random

BASE_P99 = 18.0
BASE_ERR = 0.02
RATE_PER_MIN = 20000
GATES = {"p99_relative": 1.15, "p99_ceiling_ms": 40.0, "error_delta_pp": 0.05, "error_ceiling_pct": 0.10, "min_samples": 1000}
DETECT_MIN = 3
ROLLBACK_MIN = 1
MANUAL_DETECT_MIN = 8
MANUAL_ROLLBACK_MIN = 6

CANARY = [("1%", 1, 12), ("5%", 5, 10), ("25%", 25, 10), ("50%", 50, 10), ("100%", 100, 15)]
BLUEGREEN = [("shadow replay", 0, 6), ("cutover 100%", 100, 15)]

SCENARIOS: dict[str, dict] = {
    "clean-release": {"title": "Order-entry release with no regression", "strategy": "canary", "p99_reg": 0.03, "p99_curve": 1.0, "err_reg": 0.002, "err_curve": 1.0, "expect": ("promoted", None)},
    "latency-regression": {"title": "Matching engine release with a slower order book rebuild", "strategy": "canary", "p99_reg": 1.2, "p99_curve": 0.5, "err_reg": 0.01, "err_curve": 1.0, "expect": ("rolled_back", "5%")},
    "load-dependent-errors": {"title": "Edge release that only fails under real load", "strategy": "canary", "p99_reg": 0.05, "p99_curve": 1.0, "err_reg": 1.0, "err_curve": 2.0, "expect": ("rolled_back", "25%")},
    "bluegreen-shadow-mismatch": {"title": "Blue/green cutover with a response-schema mismatch", "strategy": "bluegreen", "p99_reg": 0.0, "p99_curve": 1.0, "err_reg": 0.4, "err_curve": 1.0, "expect": ("rolled_back", "shadow replay")},
}
GUIDED = ["latency-regression", "load-dependent-errors", "clean-release"]


def _stage(name: str, sc: dict, label: str, pct: int, bake: int) -> dict:
    rng = random.Random(f"{name}:{label}")
    live = pct / 100
    samples = int(RATE_PER_MIN * live * bake) if pct else 6000
    frac = live if pct else 1.0
    noise = max(0.0, 0.03 * (3000 / max(samples, 1)) ** 0.5)
    base_p99 = BASE_P99 * (1 + rng.gauss(0, 0.015))
    base_err = max(0.0, BASE_ERR + rng.gauss(0, 0.004))
    p99 = BASE_P99 * (1 + sc["p99_reg"] * frac ** sc["p99_curve"]) * (1 + rng.gauss(0, noise))
    err_reg = sc["err_reg"] * (frac ** sc["err_curve"] if pct else 1.0)
    err = max(0.0, BASE_ERR + err_reg + rng.gauss(0, 0.004))
    gates = []

    def gate(gid: str, text: str, limit: float, value: float, ok: bool, hold: bool = False) -> None:
        gates.append({"id": gid, "label": text, "limit": limit, "value": round(value, 3), "status": "hold" if hold else ("pass" if ok else "fail")})

    gate("min_samples", "enough orders to judge", GATES["min_samples"], samples, samples >= GATES["min_samples"], hold=samples < GATES["min_samples"])
    gate("p99_relative", "p99 vs baseline (ratio)", GATES["p99_relative"], p99 / base_p99, p99 / base_p99 <= GATES["p99_relative"])
    gate("p99_ceiling_ms", "p99 ceiling (ms)", GATES["p99_ceiling_ms"], p99, p99 <= GATES["p99_ceiling_ms"])
    gate("error_delta_pp", "error rate delta vs baseline (pp)", GATES["error_delta_pp"], err - base_err, err - base_err <= GATES["error_delta_pp"])
    gate("error_ceiling_pct", "error rate ceiling (%)", GATES["error_ceiling_pct"], err, err <= GATES["error_ceiling_pct"])
    failed = [g for g in gates if g["status"] == "fail"]
    return {"name": label, "traffic_pct": pct, "bake_min": bake, "samples": samples, "canary": {"p99_ms": round(p99, 2), "err_pct": round(err, 3)},
            "baseline": {"p99_ms": round(base_p99, 2), "err_pct": round(base_err, 3)}, "gates": gates, "decision": "rollback" if failed else "promote", "breached": [g["id"] for g in failed]}


def run(name: str) -> dict:
    sc = SCENARIOS[name]
    plan = CANARY if sc["strategy"] == "canary" else BLUEGREEN
    stages, outcome, rolled_at, exposed, minutes = [], "promoted", None, 0.0, 0
    for label, pct, bake in plan:
        st = _stage(name, sc, label, pct, bake)
        stages.append(st)
        if st["decision"] == "rollback":
            outcome, rolled_at = "rolled_back", label
            exposed = RATE_PER_MIN * (pct / 100) * (DETECT_MIN + ROLLBACK_MIN)
            minutes += DETECT_MIN + ROLLBACK_MIN
            break
        minutes += bake
    all_at_once = RATE_PER_MIN * (MANUAL_DETECT_MIN + MANUAL_ROLLBACK_MIN)
    saved = 0.0 if outcome == "promoted" else round(100 * (1 - exposed / all_at_once), 1)
    return {"scenario": name, "title": sc["title"], "strategy": sc["strategy"], "gates": GATES, "stages": stages, "outcome": outcome, "rolled_back_at": rolled_at,
            "exposed_orders": int(exposed), "all_at_once_orders": int(all_at_once), "exposure_saved_pct": saved, "minutes": minutes,
            "assumptions": f"all-at-once comparison: {MANUAL_DETECT_MIN} min to notice plus {MANUAL_ROLLBACK_MIN} min to roll back by hand at {RATE_PER_MIN} orders/min; gated detection {DETECT_MIN} min, rollback {ROLLBACK_MIN} min"}
