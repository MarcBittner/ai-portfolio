"""Offline eval: the judge against windows whose right answer is fixed by how they were generated.

The label comes from the generator's cause (an mTLS gap, a CPU regression, a sick baseline...), not from the judge.
Each cause is run over many seeds so noise gets a chance to produce a false alarm.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .data import KINDS, generate
from .judge import HOLD, PROMOTE, ROLLBACK, first_detection, judge

EXPECTED = {"clean": PROMOTE, "cpu-bloat": HOLD, "mtls-off": ROLLBACK, "peak-surge": HOLD, "thin-window": HOLD, "bad-migration": ROLLBACK}
SEEDS = range(1, 31)
FLOORS = {"rollback_recall": 1.0, "false_rollback_rate": 0.0, "accuracy": 0.95}
REPORT = Path(__file__).resolve().parents[2] / "eval-report.md"


def run() -> dict:
    rows, confusion = [], {k: {PROMOTE: 0, HOLD: 0, ROLLBACK: 0} for k in EXPECTED}
    detect: dict[str, list[int]] = {}
    for kind, want in EXPECTED.items():
        assert kind in KINDS
        for seed in SEEDS:
            scn = generate(kind, seed)
            got = judge(scn)["verdict"]
            confusion[kind][got] += 1
            if want == ROLLBACK and (m := first_detection(scn)):
                detect.setdefault(kind, []).append(m)
    for kind, want in EXPECTED.items():
        n = len(SEEDS)
        rows.append({"kind": kind, "expected": want, "runs": n, "correct": confusion[kind][want], "got": confusion[kind]})
    total = sum(r["runs"] for r in rows)
    should_rb = [r for r in rows if r["expected"] == ROLLBACK]
    rb_total = sum(r["runs"] for r in should_rb)
    shouldnt = [r for r in rows if r["expected"] != ROLLBACK]
    metrics = {"rollback_recall": sum(r["correct"] for r in should_rb) / rb_total,
               "false_rollback_rate": sum(r["got"][ROLLBACK] for r in shouldnt) / sum(r["runs"] for r in shouldnt),
               "accuracy": sum(r["correct"] for r in rows) / total}
    gate = {"rollback_recall": metrics["rollback_recall"] >= FLOORS["rollback_recall"],
            "false_rollback_rate": metrics["false_rollback_rate"] <= FLOORS["false_rollback_rate"],
            "accuracy": metrics["accuracy"] >= FLOORS["accuracy"]}
    detection = {k: {"median_minute": sorted(v)[len(v) // 2], "worst_minute": max(v), "detected": len(v)} for k, v in detect.items()}
    return {"rows": rows, "metrics": metrics, "floors": FLOORS, "gate": gate, "detection": detection, "passed": all(gate.values()), "runs": total}


def markdown(r: dict) -> str:
    out = ["# Eval report", "", f"{r['runs']} windows ({len(SEEDS)} seeds per cause). Labels come from how each window was generated, not from the judge.", "",
           "| cause | expected | correct | promote | hold | rollback |", "|---|---|---|---|---|---|"]
    for x in r["rows"]:
        out.append(f"| {x['kind']} | {x['expected']} | {x['correct']}/{x['runs']} | {x['got'][PROMOTE]} | {x['got'][HOLD]} | {x['got'][ROLLBACK]} |")
    out += ["", "| metric | value | floor | gate |", "|---|---|---|---|"]
    for k, v in r["metrics"].items():
        op = "<=" if k == "false_rollback_rate" else ">="
        out.append(f"| {k} | {v:.3f} | {op} {r['floors'][k]} | {'pass' if r['gate'][k] else 'FAIL'} |")
    out += ["", "Rollback detection using only the first minutes of the window:", "", "| cause | detected | median minute | worst minute |", "|---|---|---|---|"]
    for k, d in r["detection"].items():
        out.append(f"| {k} | {d['detected']}/{len(SEEDS)} | {d['median_minute']} | {d['worst_minute']} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    res = run()
    REPORT.write_text(markdown(res))
    print(markdown(res))
    sys.exit(0 if res["passed"] else 1)
