"""Root-cause eval over seeded tickets: every scenario at several seeds, scored against
the ground truth stored with the simulated case. Offline and deterministic."""

from __future__ import annotations

import sys
from pathlib import Path

from tsdb_expert.agent import case_for, investigate
from tsdb_expert.sim import SCENARIOS

SEEDS = tuple(range(8))
GATE = 0.95
METRICS = ("cause", "localization", "action", "draft", "retrieval", "evidence", "fix")


def _fix_ok(inv: dict) -> bool:
    p = inv["proposal"]
    if p is None:
        return True
    f = p["projected"]
    if "new_limit" in f:
        return f["after"] <= 0.8
    return f["after"] * 2 <= f["before"]


def score_one(scenario_id: str, seed: int) -> dict:
    sc = SCENARIOS[scenario_id]
    truth = case_for(scenario_id, seed).truth
    inv = investigate(scenario_id, seed)
    c, p = inv["conclusion"], inv["proposal"]
    ids = {cell["id"] for cell in inv["cells"]}
    return {
        "scenario": scenario_id, "seed": seed,
        "cause": c["cause"] == truth["cause"],
        "localization": (c["dimension"], c["value"]) == (truth["dimension"], truth["value"]),
        "action": (p["kind"] if p else None) == sc.action,
        "draft": bool(p) == bool(sc.action) and (p is None or bool(
            p["draft"]["diff"] and p["draft"]["path"])),
        "retrieval": c["skill"] is not None and c["retrieved_skill"] == c["skill"],
        "evidence": bool(c["evidence"]) and all(e in ids for e in c["evidence"]),
        "fix": _fix_ok(inv),
    }


def run(seeds=SEEDS) -> dict:
    rows = [score_one(s, seed) for s in SCENARIOS for seed in seeds]
    per = {}
    for s in SCENARIOS:
        mine = [r for r in rows if r["scenario"] == s]
        per[s] = {m: round(sum(r[m] for r in mine) / len(mine), 3) for m in METRICS}
        per[s]["n"] = len(mine)
    overall = {m: round(sum(r[m] for r in rows) / len(rows), 3) for m in METRICS}
    return {"rows": rows, "per_scenario": per, "overall": overall, "gate": GATE,
            "passed": all(v >= GATE for v in overall.values()), "n": len(rows)}


def markdown(rep: dict) -> str:
    head = "| scenario | n | " + " | ".join(METRICS) + " |\n|---|---|" + "---|" * len(METRICS)
    lines = [f"| {s} | {v['n']} | " + " | ".join(str(v[m]) for m in METRICS) + " |"
             for s, v in rep["per_scenario"].items()]
    tot = f"| **all** | {rep['n']} | " + " | ".join(
        f"**{rep['overall'][m]}**" for m in METRICS) + " |"
    return "\n".join([f"# Eval report ({rep['n']} tickets)", "", head, *lines, tot, "",
                      f"Gate: every overall metric >= {rep['gate']}. "
                      f"Result: {'PASS' if rep['passed'] else 'FAIL'}.", ""])


def main() -> int:
    rep = run()
    text = markdown(rep)
    print(text)
    if "--write" in sys.argv:
        Path("eval-report.md").write_text(text)
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
