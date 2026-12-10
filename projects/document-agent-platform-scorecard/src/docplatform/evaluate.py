"""Replay many seeded hours per failure class and score the diagnosis against what was injected."""
from .pipeline import SCENARIOS, simulate
from .scorecard import after_fix, diagnose, slo_table

SEEDS = range(100, 115)
FIXED_SLO = {"bad_release": "cost", "backlog": "freshness", "duplicate_writes": "integrity"}


def evaluate() -> dict:
    rows = []
    for scenario in SCENARIOS:
        right = error_alert = improved = 0
        for seed in SEEDS:
            hour = simulate(scenario, seed)
            right += diagnose(hour)["cause"] == scenario
            error_alert += next(s for s in slo_table(hour) if s["id"] == "success")["state"] == "breach"
            if scenario in FIXED_SLO:
                before, after, _ = after_fix(scenario, seed)
                key = FIXED_SLO[scenario]
                b = next(s for s in slo_table(before) if s["id"] == key)["burn"]
                a = next(s for s in slo_table(after) if s["id"] == key)["burn"]
                improved += a < b
        n = len(SEEDS)
        rows.append({"class": scenario, "hours": n, "diagnosed": right, "error_rate_alert_fired": error_alert,
                     "fix_reduced_burn": improved if scenario in FIXED_SLO else None})
    passed = all(r["diagnosed"] >= 14 and r["fix_reduced_burn"] in (None, r["hours"]) for r in rows)
    return {"rows": rows, "gate": "pass" if passed else "fail",
            "gate_rule": "each class diagnosed in at least 14 of 15 hours, and every fix lowers the burn it targets"}


if __name__ == "__main__":
    import json
    import sys
    result = evaluate()
    print(json.dumps(result, indent=1))
    sys.exit(result["gate"] != "pass")
