"""Eval over seeded scenario variants. The answer key is the injected fault, not the diagnoser's output."""

from __future__ import annotations

from .account import FAULTS, KINDS, build
from .diagnose import diagnose

GATE = 1.0


def run(per_kind: int = 12) -> dict:
    rows = []
    for kind in KINDS:
        n = right = verified = valid = fp = healthy = 0
        miss: list[str] = []
        for seed in range(per_kind * len(FAULTS[kind])):
            s = build(kind, seed)
            r = diagnose(s)
            n += 1
            want = s.fault or "none"
            right += r["root_cause"] == want
            verified += r["verification"]["after_failing"] == 0
            valid += not r["problems"]
            if s.fault is None:
                healthy += 1
                fp += bool(r["steps"])
            if r["root_cause"] != want:
                miss.append(f"{s.id}: got {r['root_cause']}, injected {want}")
        rows.append({"kind": kind, "cases": n, "root_cause_correct": right / n, "fix_verified": verified / n, "record_valid": valid / n,
                     "healthy_cases": healthy, "false_alarms": fp, "misses": miss[:3]})
    ok = all(r["root_cause_correct"] >= GATE and r["fix_verified"] >= GATE and r["record_valid"] >= GATE and r["false_alarms"] == 0 for r in rows)
    return {"rows": rows, "gate": f"every column {GATE:.0%} and zero false alarms on healthy cases", "passed": ok}
