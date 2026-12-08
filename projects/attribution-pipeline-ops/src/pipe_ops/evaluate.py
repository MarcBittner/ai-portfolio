"""Root-cause eval over seeded incidents: every scenario at several seeds, scored
against the ground truth stored with the scenario. Offline and deterministic."""

from __future__ import annotations

import sys
from pathlib import Path

from pipe_ops.agent import CAUSE_SKILL, investigate
from pipe_ops.events import SCENARIOS

SEEDS = tuple(range(8))
GATE = 0.95
METRICS = ("cause", "localization", "action", "draft", "retrieval", "evidence")


def score_one(scenario_id: str, seed: int) -> dict:
    sc = SCENARIOS[scenario_id]
    inv = investigate(scenario_id, seed)
    c, p = inv["conclusion"], inv["proposal"]
    ids = {cell["id"] for cell in inv["cells"]}
    return {
        "scenario": scenario_id, "seed": seed,
        "cause": c["cause"] == sc.cause,
        "localization": (c["dimension"], c["value"]) == (sc.dimension, sc.value),
        "action": (p["kind"] if p else None) == sc.action,
        "draft": bool(p) == bool(sc.action) and (p is None or bool(
            p["draft_pr"]["diff"] and p["draft_pr"]["path"])),
        "retrieval": c["skill"] == CAUSE_SKILL[sc.cause],
        "evidence": bool(c["evidence"]) and all(e in ids for e in c["evidence"]),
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
    return "\n".join([f"# Eval report ({rep['n']} incidents)", "", head, *lines, tot, "",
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
