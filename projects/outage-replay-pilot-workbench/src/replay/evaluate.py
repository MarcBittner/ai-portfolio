"""One-command eval: 4 incident classes x 8 seeds, then each signal removed in turn.
`python -m replay.evaluate --write` prints the tables and writes eval-report.md."""

from __future__ import annotations

import sys
from pathlib import Path

from replay.analysis import ALL_KINDS
from replay.replay import run, summarize
from replay.scenarios import SCENARIOS

SEEDS = range(8)
GATE = {"correct": 0.95, "recall": 0.8, "precision": 0.8}


def evaluate() -> dict:
    per = {}
    for sid in SCENARIOS:
        per[sid] = summarize([run(sid, s)["card"] for s in SEEDS])
    allc = [run(sid, s)["card"] for sid in SCENARIOS for s in SEEDS]
    overall = summarize(allc)
    ablation = {}
    for drop in ALL_KINDS:
        kinds = [k for k in ALL_KINDS if k != drop]
        ablation[drop] = {sid: summarize([run(sid, s, kinds)["card"] for s in SEEDS])["correct"]
                          for sid in SCENARIOS}
    failures = [f"{k}: {overall[k]} < {v}" for k, v in GATE.items()
                if overall[k] is not None and overall[k] < v]
    if overall["false_causes"]:
        failures.append(f"false_causes: {overall['false_causes']} > 0")
    return {"per": per, "overall": overall, "ablation": ablation, "gate": GATE,
            "passed": not failures, "failures": failures}


def table(rep: dict) -> str:
    rows = ["| incident class | seeds | correct | median min to correct | evidence recall | precision | false causes |",
            "|---|---|---|---|---|---|---|"]
    for sid, r in {**rep["per"], "ALL": rep["overall"]}.items():
        rows.append(f"| {sid} | {r['n']} | {r['correct']} | {r['median_minutes']} | "
                    f"{r['recall']} | {r['precision']} | {r['false_causes']} |")
    abl = ["", "Correct rate when one signal is not connected:", "",
           "| signal removed | " + " | ".join(SCENARIOS) + " |",
           "|---|" + "---|" * len(SCENARIOS)]
    for drop, r in rep["ablation"].items():
        abl.append(f"| {drop} | " + " | ".join(str(r[s]) for s in SCENARIOS) + " |")
    verdict = "PASS" if rep["passed"] else "FAIL: " + "; ".join(rep["failures"])
    return "\n".join(rows + abl + ["", f"Gate (correct >= {GATE['correct']}, recall >= "
                                    f"{GATE['recall']}, precision >= {GATE['precision']}, no false "
                                    f"causes): {verdict}"])


if __name__ == "__main__":
    rep = evaluate()
    out = table(rep)
    print(out)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(
            "# Eval report\n\nSynthetic incidents only: this grades the analysis against "
            "generated outages with stored ground truth, not against real traffic.\n\n" + out + "\n")
    sys.exit(0 if rep["passed"] else 1)
