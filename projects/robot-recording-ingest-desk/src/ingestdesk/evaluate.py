"""Offline eval of the deterministic core: timestamp unit detection and anomaly detection, per class. Exit 1 if a gate fails."""

from __future__ import annotations

import sys

from . import plan
from . import profile as P

GATES = {"unit_accuracy": 0.9, "anomaly_precision": 0.9, "anomaly_recall": 0.75, "semantic_rules_precision": 1.0}
E = 1_794_506_640


def _csv(col: str, values: list) -> str:
    return col + "\n" + "\n".join("" if v is None else str(v) for v in values) + "\n"


def _series(kind: str) -> list:
    step = {"ms": 10, "s": 0.01, "us": 10_000, "ns": 10_000_000}
    scale = {"ms": 1000, "s": 1, "us": 10**6, "ns": 10**9}
    return [round(E * scale[kind] + i * step[kind], 6) for i in range(120)] if kind in step else []


UNIT_CASES = [
    ("t_ms", _series("ms"), "ms"), ("ts_ns", _series("ns"), "ns"), ("stamp", _series("s"), "s"), ("time_us", _series("us"), "us"),
    ("stamp_ms", _series("s"), "s"), ("ts_ns", _series("ms"), "ms"), ("timestamp", _series("ns"), "ns"),
    ("boot_t_ms", list(range(0, 2400, 20)), "ms"), ("time_s", [round(i * 0.02, 3) for i in range(120)], "s"),
    ("t", _series("us"), "us"), ("ts", _series("ms"), "ms"), ("time_ns", _series("s"), "s"),
]

# (label, timestamps in ms, injected faults). Hard cases the rules are expected to miss are marked.
_BASE = [E * 1000 + i * 10 for i in range(300)]


def _gap(): return [t for i, t in enumerate(_BASE) if not 100 <= i < 120]
def _dup(): return _BASE[:50] + [_BASE[49]] + _BASE[51:]
def _order(): return _BASE[:80] + [_BASE[81], _BASE[80]] + _BASE[82:]
def _jitter(): return [t + (i * 7919 % 4) for i, t in enumerate(_BASE)]
def _slow_drift(): return [E * 1000 + round(i * 10.4) for i in range(300)]
def _small_gap(): return [t for i, t in enumerate(_BASE) if i not in (100, 101)]


ANOMALY_CASES = [
    ("clean", _BASE, set()), ("clean_jitter", _jitter(), set()), ("gap", _gap(), {"gap"}), ("dup", _dup(), {"duplicate_time"}),
    ("order", _order(), {"out_of_order"}), ("clean_drift", _slow_drift(), set()), ("small_gap_missed", _small_gap(), {"gap"}),
]
SEM_CASES = [("j1_deg", "angle"), ("accel.x", "acceleration"), ("gyro.z", "angular_velocity"), ("v", "velocity"), ("x", "position"),
             ("exposure_us", "exposure"), ("motor_temp", "temperature"), ("bus_voltage", "voltage"), ("wrench_fz", None), ("tcp_fz", None), ("foo", None)]


def _kinds(ts: list[int]) -> set[str]:
    text = "t_ms,v\n" + "\n".join(f"{t},1.0" for t in ts) + "\n"
    return {f["kind"] for f in P.profile("x.csv", text)["findings"]}


def run() -> dict:
    ok = 0
    per_unit: dict[str, dict] = {}
    for col, vals, want in UNIT_CASES:
        got = P.profile("u.csv", _csv(col, vals))["time"]
        right = bool(got) and got["unit"] == want
        ok += right
        c = per_unit.setdefault(want, {"n": 0, "right": 0})
        c["n"] += 1
        c["right"] += right
    tp = fp = fn = 0
    per_an: dict[str, dict] = {}
    for label, ts, want in ANOMALY_CASES:
        got = _kinds(ts) & {"gap", "duplicate_time", "out_of_order"}
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
        per_an[label] = {"expected": sorted(want), "got": sorted(got)}
    rule_hits = [(c, w, plan.rule_semantic(c)) for c, w in SEM_CASES if w]
    rule_prec = sum(g == w for _, w, g in rule_hits) / len(rule_hits)
    unmapped = [c for c, w in SEM_CASES if w is None and plan.rule_semantic(c)]
    metrics = {"unit_accuracy": round(ok / len(UNIT_CASES), 3), "anomaly_precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
               "anomaly_recall": round(tp / (tp + fn), 3) if tp + fn else 1.0, "semantic_rules_precision": round(rule_prec, 3)}
    return {"metrics": metrics, "gates": GATES, "gate": all(metrics[k] >= v for k, v in GATES.items()) and not unmapped,
            "per_unit": per_unit, "per_anomaly_case": per_an, "left_for_model": [c for c, w in SEM_CASES if w is None],
            "wrongly_ruled": unmapped, "sizes": {"unit": len(UNIT_CASES), "anomaly": len(ANOMALY_CASES), "semantic": len(SEM_CASES)}}


if __name__ == "__main__":
    out = run()
    print(out["metrics"], "PASS" if out["gate"] else "FAIL")
    sys.exit(0 if out["gate"] else 1)
