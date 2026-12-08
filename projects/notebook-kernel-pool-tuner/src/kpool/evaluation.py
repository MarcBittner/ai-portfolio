"""Scored set: the optimiser against today's policy, and a labelled list of proposals the gate must classify."""

from kpool import advisor, sim, traces

MIN_SAVING_PCT = 25.0

PROPOSALS = [
    ("weekday", {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 2048}, "accepted"),
    ("weekday", {"idle_ttl_min": 2, "warm_pool": 0, "mem_limit_mb": 512}, "rejected"),
    ("weekday", {"idle_ttl_min": 60, "warm_pool": 0, "mem_limit_mb": 4096}, "rejected"),
    ("weekday", {"idle_ttl_min": 30, "warm_pool": 4, "mem_limit_mb": 1024}, "rejected"),
    ("launch_spike", {"idle_ttl_min": 20, "warm_pool": 2, "mem_limit_mb": 2048}, "accepted"),
    ("launch_spike", {"idle_ttl_min": 20, "warm_pool": 0, "mem_limit_mb": 2048}, "rejected"),
    ("heavy_models", {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 4096}, "accepted"),
    ("heavy_models", {"idle_ttl_min": 20, "warm_pool": 1, "mem_limit_mb": 1024}, "rejected"),
    ("heavy_models", {"idle_ttl_min": 20}, "unparsable"),
]


def evaluate() -> dict:
    rows = []
    for t in traces.TRACES:
        today, best = sim.evaluate(t, sim.Policy(**sim.TODAY)), sim.optimum(t)
        saving = round(100 * (1 - best["metrics"]["cost_usd"] / today["metrics"]["cost_usd"]), 1)
        rows.append({"trace": t, "today_usd": today["metrics"]["cost_usd"], "today_meets_slo": today["meets_slo"],
                     "best_policy": best["policy"], "best_usd": best["metrics"]["cost_usd"], "saving_pct": saving,
                     "pass": best["meets_slo"] and saving >= MIN_SAVING_PCT})
    gate = []
    for t, prop, expect in PROPOSALS:
        got = advisor.judge(t, prop if len(prop) == 3 else None, "eval")["verdict"]
        gate.append({"trace": t, "proposal": prop, "expected": expect, "got": got, "pass": got == expect})
    ok = all(r["pass"] for r in rows) and all(g["pass"] for g in gate)
    return {"optimiser": rows, "proposal_gate": gate, "min_saving_pct": MIN_SAVING_PCT, "pass": ok,
            "summary": f"{sum(r['pass'] for r in rows)}/{len(rows)} traces meet the targets at least {MIN_SAVING_PCT:.0f}% cheaper; "
                       f"{sum(g['pass'] for g in gate)}/{len(gate)} proposals classified as labelled"}
