"""Offline regression gate: injected faults and near misses, plus the brief validator."""

from __future__ import annotations

import json
import random
from typing import Any

from . import brief, detect, fleet, plan

KINDS = ("domain_down", "durability_critical", "durability_at_risk", "correlated_batch",
         "placement_violation", "patch_overdue")
FAULTS = ("none", "rack", "misplaced-rack", "two-shards", "three-shards", "placement",
          "overdue", "near-batch", "near-overdue", "one-shard", "batch")


def case(fault: str, seed: int) -> tuple[fleet.Fleet, set[tuple[str, str]]]:
    rng = random.Random(seed)
    f = fleet.healthy(seed)
    v = rng.randint(1, fleet.VAULTS)
    vault, slot = f"vault-{v:02d}", rng.randrange(fleet.SLOTS)
    pods = fleet.pods_of(f, v)
    rack = f"rack-{rng.randint(1, fleet.RACKS):02d}"
    want: set[tuple[str, str]] = set()
    if fault == "rack":
        fleet.rack_down(f, rack)
        want = {("domain_down", rack)}
    elif fault == "misplaced-rack":
        fleet.misplace(f, v, rack, 4)
        fleet.rack_down(f, rack)
        want = {("domain_down", rack), ("durability_critical", vault),
                ("placement_violation", vault)}
    elif fault in ("one-shard", "two-shards", "three-shards"):
        for p in rng.sample(pods, {"one-shard": 1, "two-shards": 2, "three-shards": 3}[fault]):
            p.failed.add(slot)
        if fault == "two-shards":
            want = {("durability_at_risk", vault)}
        if fault == "three-shards":
            want = {("durability_critical", vault)}
    elif fault == "placement":
        fleet.misplace(f, v, rack, 5)
        want = {("placement_violation", vault)}
    elif fault in ("overdue", "near-overdue"):
        fleet.unpatched(f, (v,), 45 if fault == "overdue" else 29)
        if fault == "overdue":
            want = {("patch_overdue", "kernel-fix")}
    elif fault in ("batch", "near-batch"):
        batch = rng.choice(fleet.BATCHES)
        spots = [(p.id, s) for p in f.pods.values() for s in range(fleet.SLOTS)
                 if f.batch(p.id, s) == batch]
        used: set[int] = set()
        for pid, s in rng.sample(spots, len(spots)):
            if len(used) == (9 if fault == "batch" else 4):
                break
            if s not in used:
                used.add(s)
                f.pods[pid].failed.add(s)
        if fault == "batch":
            want = {("correlated_batch", batch)}
    return f, want


BAD_BRIEFS = {
    "unknown citation": "Likely cause: the rack lost its power [E9]\nNext actions: restore the rack power first [E9]",
    "invented number": "Likely cause: 12000 objects were lost here [E1]\nNext actions: restore the rack power first [E1]",
    "no citation": "Likely cause: the rack lost its power\nNext actions: wait for the power to return",
    "bare ids": "Likely cause: E1, E2.\nNext actions: E2, E3.",
    "vague cause": "Likely cause: high load across the whole fleet [E1]\nNext actions: restore the rack power first [E1]",
    "wrong shape": "Everything is probably fine [E1].",
}


def run(seeds: int = 8) -> dict[str, Any]:
    per = {k: {"tp": 0, "fp": 0, "fn": 0} for k in KINDS}
    cases = unsafe = waves = 0
    for fault in FAULTS:
        for s in range(seeds):
            f, want = case(fault, 100 + s)
            got = {(a["kind"], a["subject"]) for a in detect.alerts(f)}
            cases += 1
            for kind in KINDS:
                g = {x for x in got if x[0] == kind}
                w = {x for x in want if x[0] == kind}
                per[kind]["tp"] += len(g & w)
                per[kind]["fp"] += len(g - w)
                per[kind]["fn"] += len(w - g)
            fleet.unpatched(f, (1 + s % fleet.VAULTS,), 40)
            wave = plan.next_wave(f)
            if wave:
                waves += 1
                unsafe += plan.check(f, wave)["blocked"]
    for v in per.values():
        v["precision"] = round(v["tp"] / (v["tp"] + v["fp"]), 3) if v["tp"] + v["fp"] else None
        v["recall"] = round(v["tp"] / (v["tp"] + v["fn"]), 3) if v["tp"] + v["fn"] else None
    sample = detect.alerts(fleet.scenario("rack-power"))
    caught = {k: bool(brief.validate(t, sample)) for k, t in BAD_BRIEFS.items()}
    passed = (unsafe == 0 and all(caught.values())
              and all((v["precision"] or 0) >= 0.95 and (v["recall"] or 0) >= 0.95
                      for v in per.values()))
    return {"cases": cases, "per_class": per, "waves_checked": waves, "unsafe_waves": unsafe,
            "bad_briefs_rejected": caught, "passed": passed,
            "gate": "precision and recall >= 0.95 per class, 0 unsafe waves, every bad brief rejected",
            "note": "Labels come from the injected fault, not from the detector. This is a "
                    "regression gate on synthetic data, not a measure of real-fleet accuracy."}


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
