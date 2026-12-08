"""Fault-injection check: start from a clean stamp, inject one fault, expect exactly that rule; near-misses must stay silent.
The generator was written with the rules, so this guards regressions; it is not a benchmark."""

from __future__ import annotations

import random
from typing import Any

from . import checks
from .fleet import Fleet, Stamp, clean_stamp

FAULTS: dict[str, dict[str, Any]] = {
    "P1": {"pipeline_auth": "client_secret"}, "P3": {"runner": "hosted"}, "P4": {"image_scan": False},
    "N1": {"data_store_public": True}, "K1": {"cmk": False}, "K2": {"purge_protection": False},
    "D1": {"zone_redundant": False}, "D2": {"dr_region": ""}, "D3": {"dr_region": "westus"},
    "D4": {"replication_lag_min": 40}, "D6": {"last_dr_test_days": 200}, "O1": {"sentinel": False},
    "A3": {"break_glass": False},
}
NEAR_MISS = [
    {"replication_lag_min": 15}, {"last_dr_test_days": 180}, {"pipeline_secret_age_days": 400},
    {"rto_target_min": 115}, {"runner": "self-hosted", "approval_gate": True},
]
REGIONS = ["eastus2", "centralus", "southcentralus"]


def _one(rng: random.Random, i: int, **over: Any) -> Fleet:
    base = clean_stamp(f"Eval {i} Health", f"sub-{2000 + i}", rng.choice(REGIONS), f"10.30.{i * 4 % 256}.0/22")
    base.update(over)
    return Fleet(stamps=[Stamp(**base)])


def run(seed: int = 7, per_rule: int = 6) -> dict[str, Any]:
    rng = random.Random(seed)
    rows, i = {}, 0
    for rule, fault in FAULTS.items():
        tp = fp = fn = 0
        for _ in range(per_rule):
            i += 1
            got = {f["rule"] for f in checks.check_fleet(_one(rng, i, **fault))}
            tp += rule in got
            fn += rule not in got
            fp += len(got - {rule})
        rows[rule] = {"tp": tp, "fn": fn, "extra_rules": fp}
    clean_fp = 0
    for _ in range(per_rule * 3):
        i += 1
        clean_fp += len(checks.check_fleet(_one(rng, i)))
    near_fp = 0
    for nm in NEAR_MISS:
        i += 1
        near_fp += len(checks.check_fleet(_one(rng, i, **nm)))
    recall = sum(r["tp"] for r in rows.values()) / (per_rule * len(rows))
    extra = sum(r["extra_rules"] for r in rows.values()) + clean_fp + near_fp
    return {"per_rule": rows, "recall": round(recall, 3), "clean_false_positives": clean_fp,
            "near_miss_false_positives": near_fp, "extra_rule_hits": extra,
            "gate": recall >= 0.95 and extra == 0, "cases": per_rule * len(rows) + per_rule * 3 + len(NEAR_MISS)}
