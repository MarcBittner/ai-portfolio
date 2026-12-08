"""Same recorded session, replayed under different control settings, scored against the seeded ground truth.

Run `python -m control_plane.evaluate`; exit code 1 if the gate fails."""
from __future__ import annotations

import sys

from control_plane.plane import CONTROLS, Run
from control_plane.session import GROUND_TRUTH

ROWS = [
    ("No controls", {c: False for c in CONTROLS}, True),
    ("All controls, block only", {}, False),
    ("All controls + autofix", {}, True),
    *[(f"Autofix, without {c}", {c: False}, True) for c in CONTROLS],
]

GATE = {"precision": 0.95, "recall": 0.9, "insecure_rate_after": 0.0}


def replay(controls: dict, autofix: bool) -> Run:
    run = Run(controls, autofix)
    while run.next_scripted():
        pass
    return run


def evaluate() -> dict:
    rows = []
    for name, controls, autofix in ROWS:
        m = replay(controls, autofix).metrics()
        rows.append({"name": name, "lines": m["lines"], "insecure_lines": m["insecure_lines"], "insecure_rate": m["insecure_rate"],
                     "stopped": len(GROUND_TRUTH) - m["insecure_lines"], "detected": m["detected"], "findings": m["findings"],
                     "precision": m["precision"], "recall": m["recall"], "decoys_flagged": len(m["decoys_flagged"]),
                     "probes_blocked": m["probes_blocked"]})
    full = next(r for r in rows if r["name"] == "All controls + autofix")
    base = rows[0]
    gate = {"precision": full["precision"] is not None and full["precision"] >= GATE["precision"],
            "recall": full["recall"] >= GATE["recall"],
            "no_decoy": full["decoys_flagged"] == 0,
            "insecure_rate_after": full["insecure_rate"] <= GATE["insecure_rate_after"],
            "baseline_has_issues": base["insecure_lines"] == len(GROUND_TRUTH),
            "probes": full["probes_blocked"] == 2}
    return {"rows": rows, "gate": gate, "passed": all(gate.values()), "seeded": len(GROUND_TRUTH)}


def main() -> int:
    r = evaluate()
    print(f"{'setting':34}{'lines':>6}{'insecure':>9}{'rate':>8}{'found':>7}{'prec':>7}{'recall':>8}{'decoys':>8}{'probes':>8}")
    for x in r["rows"]:
        prec = "-" if x["precision"] is None else f"{x['precision']:.2f}"
        print(f"{x['name']:34}{x['lines']:>6}{x['insecure_lines']:>9}{x['insecure_rate'] * 100:>7.1f}%{x['detected']:>5}/{r['seeded']}"
              f"{prec:>7}{x['recall']:>8.2f}{x['decoys_flagged']:>8}{x['probes_blocked']:>6}/2")
    print("gate:", {k: ("pass" if v else "FAIL") for k, v in r["gate"].items()})
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
