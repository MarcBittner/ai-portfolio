"""Verdict accuracy per scenario class over seeded data. `python -m campaign_health.evaluate`."""

from __future__ import annotations

import sys
from functools import lru_cache

from .checks import anomalies, verdict
from .data import CLIENTS, SCENARIOS, TRUTH, warehouse

SEEDS = range(1, 9)
GATE = 0.95


@lru_cache(maxsize=1)
def report() -> dict:
    rows = []
    for scenario in SCENARIOS:
        right = baseline = total = 0
        for client in CLIENTS:
            for seed in SEEDS:
                db = warehouse.__wrapped__(client, scenario, seed)
                got = verdict(db)
                total += 1
                right += (got["verdict"], got["source"]) == TRUTH[scenario]
                # baseline: a plain alert can only say "look at this" or "fine"
                alarm = any(a["flagged"] for a in anomalies(db))
                baseline += ("unexplained" if alarm else "healthy") == TRUTH[scenario][0]
                db.close()
        rows.append({"scenario": scenario, "title": SCENARIOS[scenario], "n": total,
                     "accuracy": round(right / total, 3),
                     "baseline": round(baseline / total, 3)})
    return {"rows": rows, "gate": GATE, "passed": all(r["accuracy"] >= GATE for r in rows)}


def main() -> int:
    result = report()
    print(f"{'scenario':14}{'cases':>6}{'verdict+source':>16}{'alert-only':>12}")
    for r in result["rows"]:
        print(f"{r['scenario']:14}{r['n']:>6}{r['accuracy']:>16.3f}{r['baseline']:>12.3f}")
    print(f"gate (every class >= {GATE}): {'PASS' if result['passed'] else 'FAIL'}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
