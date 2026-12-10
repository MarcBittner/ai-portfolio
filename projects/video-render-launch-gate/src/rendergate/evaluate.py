"""Run every scenario over many seeds and compare each platform's verdict with the one its construction implies."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from .gate import HOLD, ROLLBACK, SHIP, judge_launch
from .pipeline import PLATFORMS, SCENARIOS, simulate

SEEDS = 30
FLOOR = 0.95


def expected(scenario: str, platform: str) -> str:
    if scenario == "unsafe":
        return ROLLBACK
    if scenario in ("gpu", "cost"):
        return HOLD
    if scenario == "ios" and platform == "ios":
        return ROLLBACK
    if scenario == "small" and platform == "android":
        return HOLD
    return SHIP


@lru_cache(maxsize=1)
def run(seeds: int = SEEDS) -> dict:
    rows = []
    for sid, s in SCENARIOS.items():
        right = total = 0
        for seed in range(100, 100 + seeds):
            verdicts = judge_launch(simulate(sid, seed))["platforms"]
            for p in PLATFORMS:
                total += 1
                right += verdicts[p]["verdict"] == expected(sid, p)
        rows.append({"scenario": s.title, "correct": right, "total": total, "accuracy": right / total})
    return {"rows": rows, "floor": FLOOR, "passed": all(r["accuracy"] >= FLOOR for r in rows)}


def main() -> int:
    res = run()
    lines = ["# Eval report", "", f"{SEEDS} seeds per scenario, four platforms each. The expected verdict comes from how the scenario is built, not from the gate.", "",
             "| scenario | correct | accuracy |", "|---|---|---|"]
    lines += [f"| {r['scenario']} | {r['correct']}/{r['total']} | {r['accuracy']:.3f} |" for r in res["rows"]]
    lines += ["", f"Floor per scenario: {FLOOR}. Gate: {'pass' if res['passed'] else 'FAIL'}.", ""]
    Path("eval-report.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
