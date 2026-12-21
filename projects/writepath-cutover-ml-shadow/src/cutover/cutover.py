"""Dual-write cutover of an invoice write path, with reconciliation and rollback."""

from __future__ import annotations

import random

STAGES = [("shadow", 0), ("canary", 5), ("half", 50), ("full", 100)]
MAX_MISMATCH = 0.002


def simulate(inject_bug: bool, orders: int = 2000, seed: int = 11) -> dict:
    rng = random.Random(seed)
    legacy, service = {}, {}
    log = []
    stage_i = 0
    failed_customers = 0
    for stage, pct in STAGES:
        mism = 0
        wrote = 0
        for _ in range(orders // len(STAGES)):
            oid = len(legacy)
            amt = round(rng.uniform(80, 4000), 2)
            legacy[oid] = amt
            svc_amt = amt
            if inject_bug and stage != "shadow" and rng.random() < 0.03:
                svc_amt = round(amt, 1)
            service[oid] = svc_amt
            wrote += 1
            if svc_amt != amt:
                mism += 1
        rate = mism / wrote
        ok = rate <= MAX_MISMATCH
        log.append({"stage": stage, "traffic_pct": pct, "writes": wrote, "mismatches": mism,
                    "mismatch_rate": round(rate, 4), "customer_errors": 0,
                    "action": "advance" if ok else "rollback to legacy writes, keep service in shadow"})
        if not ok:
            break
        stage_i += 1
    final = STAGES[min(stage_i, len(STAGES) - 1)][0] if stage_i < len(STAGES) else "full"
    return {"inject_bug": inject_bug, "stages": log, "final_stage": final,
            "customer_errors": failed_customers,
            "outcome": "cut over to the service; legacy write path retired" if stage_i == len(STAGES)
            else "rolled back at the gate; customers kept writing to the legacy path"}
