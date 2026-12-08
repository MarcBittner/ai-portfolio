"""Offline eval: generated incidents of each class plus quiet days. Prints per-class numbers; non-zero exit on a regression."""

from __future__ import annotations

import sys
from typing import Any

from . import engine
from . import scenarios as sc

SEEDS = range(1, 11)
GATE = 1.0


def run() -> dict[str, Any]:
    rows = []
    for kind in sc.KINDS:
        found = valid = missed_by_alarms = 0
        leads: list[float] = []
        for seed in SEEDS:
            scn = sc.build(kind, seed)
            a = engine.analyze(scn)
            gap = next((i for i in a["signals"] if i["metric"] == a["earliest_gap"]), None)
            if gap and gap["metric"] == scn["cause"]:
                found += 1
                p = gap["proposal"]
                if p["accepted"]:
                    valid += 1
                    leads.append(float(p["lead_min"]))
            if a["replay"]["detected_by"] == "customer ticket":
                missed_by_alarms += 1
        n = len(SEEDS)
        rows.append({"class": kind, "n": n, "cause_found": found / n, "proposal_valid": valid / n,
                     "alarms_missed": missed_by_alarms / n, "mean_lead_min": round(engine.mean_fsum(leads), 1)})
    quiet_ok = 0
    for seed in SEEDS:
        base = sc.series(None, seed)
        scn = {"series": base, "quiet": sc.series(None, seed + 1000), "rules": sc.EXISTING_RULES, "impact_start": None, "ticket_min": None}
        if not [m for m in sc.SIGNALS if engine.onset(base[m]) is not None] and not any(
                engine.fires_at(base[r["metric"]], r["threshold"], r["for_min"]) for r in scn["rules"]):
            quiet_ok += 1
    rows.append({"class": "quiet day", "n": len(SEEDS), "cause_found": quiet_ok / len(SEEDS),
                 "proposal_valid": quiet_ok / len(SEEDS), "alarms_missed": 0.0, "mean_lead_min": 0.0})
    passed = all(r["cause_found"] >= GATE and r["proposal_valid"] >= GATE for r in rows)
    return {"rows": rows, "gate": GATE, "passed": passed}


def main() -> int:
    r = run()
    print(f"{'class':18}{'n':>3} {'cause found':>12} {'proposal ok':>12} {'alarms missed':>14} {'mean lead':>10}")
    for x in r["rows"]:
        print(f"{x['class']:18}{x['n']:>3} {x['cause_found']:>12.0%} {x['proposal_valid']:>12.0%} {x['alarms_missed']:>14.0%} {x['mean_lead_min']:>8.1f}m")
    print("gate", "PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
