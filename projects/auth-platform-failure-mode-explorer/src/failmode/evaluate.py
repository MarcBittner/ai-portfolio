"""Offline eval: root cause per class over generated variants, evidence integrity, mitigation value, policy."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import agent, failures, policy, sim
from .telemetry import KEYS

VARIANTS = 12
GATE_ACC = 0.95


def run() -> dict[str, Any]:
    per: dict[str, dict[str, int]] = {}
    bad_links = 0
    for k in KEYS:
        want = None if k == "false_alarm" else k
        ok = 0
        for seed in range(VARIANTS):
            inv = agent.investigate(k, seed)
            ids = {e["id"] for e in inv["evidence"]}
            bad_links += sum(1 for c in inv["cites"] if c not in ids) + (0 if inv["cites"] else 1)
            good = inv["root_cause"] == want and (k != "false_alarm" or inv["verdict"] == "no_action")
            ok += good
        per[k] = {"correct": ok, "n": VARIANTS}
    helps = all(r["burn_after_pct"] < r["burn_before_pct"] for fk in failures.FAILURES
                for r in agent.recommend(fk, sim.simulate(failures.FAILURES[fk])) if r["mutating"])
    pol = [policy.check(s["agent"], s["action"], s["tenant"], s["degraded"])["decision"] == s["expect"]
           for s in policy.SAMPLES]
    out = {
        "per_class": {k: {**v, "accuracy": round(v["correct"] / v["n"], 2)} for k, v in per.items()},
        "evidence_links_broken": bad_links,
        "every_mitigation_reduces_blast": helps,
        "policy": {"correct": sum(pol), "n": len(pol)},
        "variants_per_class": VARIANTS,
    }
    out["pass"] = (all(v["accuracy"] >= GATE_ACC for v in out["per_class"].values())
                   and bad_links == 0 and helps and all(pol))
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["pass"] else 1)
