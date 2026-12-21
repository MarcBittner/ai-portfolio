"""Shadow run: the rule engine decides, the model runs beside it, gates decide promotion."""

from __future__ import annotations

from . import sim

GATES = {"accuracy_gain_min": 0.02, "psi_max": 0.2, "latency_us_max": 500.0,
         "cost_ratio_max": 8.0}
_CACHE: dict = {}


def _trained() -> tuple[sim.Model, list[sim.Invoice]]:
    if "m" not in _CACHE:
        train = sim.make(3000, seed=1)
        _CACHE["m"] = (sim.Model().fit(train), train)
    return _CACHE["m"]


def run(fuel_shift: float = 0.0, n: int = 1500) -> dict:
    model, train = _trained()
    live = sim.make(n, seed=7, fuel_shift=fuel_shift)
    r_pred, r_us = sim.timed(sim.rule_engine, [d.x for d in live])
    m_pred, m_us = sim.timed(model.predict, [d.x for d in live])
    rs, ms = sim.score(r_pred, live), sim.score(m_pred, live)
    drift = {f: round(sim.psi([d.x[j] for d in train], [d.x[j] for d in live]), 3)
             for j, f in enumerate(sim.FEATURES)}
    worst = max(drift, key=drift.get)
    disagree = sum(a != b for a, b in zip(r_pred, m_pred, strict=True))
    checks = [
        ("accuracy", ms["accuracy"] - rs["accuracy"] >= GATES["accuracy_gain_min"],
         f"model {ms['accuracy']} vs rules {rs['accuracy']} (needs +{GATES['accuracy_gain_min']})"),
        ("drift", drift[worst] <= GATES["psi_max"],
         f"worst PSI {drift[worst]} on {worst} (limit {GATES['psi_max']})"),
        ("latency", m_us <= GATES["latency_us_max"],
         f"{m_us:.0f} us per invoice (limit {GATES['latency_us_max']:.0f})"),
        ("cost", sim.COST_PER_1K["model"] / sim.COST_PER_1K["rules"] <= GATES["cost_ratio_max"],
         f"{sim.COST_PER_1K['model'] / sim.COST_PER_1K['rules']:.1f}x the rule engine per 1k invoices"),
    ]
    ok = all(c[1] for c in checks)
    return {"fuel_shift": fuel_shift, "n": n, "rules": {**rs, "latency_us": round(r_us, 1)},
            "model": {**ms, "latency_us": round(m_us, 1)}, "drift_psi": drift,
            "disagreements": disagree,
            "cost_per_1k": sim.COST_PER_1K,
            "gates": [{"name": n_, "pass": p, "detail": d} for n_, p, d in checks],
            "decision": "promote model" if ok else "hold: keep rules as the decider, model stays in shadow"}
