"""Offline eval: seeded defects with known labels, scored per check and for the ready/blocked decision.

Labels come from the mutation that was applied (or the hand-written label on a customer),
never from the rubric, so a rubric that misses or invents a finding shows up as a miss.
"""

from __future__ import annotations

import copy
import random
from typing import Any

from .assess import BY_ID
from .data import CUSTOMERS, good_agent, good_infra, good_values, make_traces
from .plan import build_plan, generate

MUTATIONS: dict[str, Any] = {
    "INF-PDB": lambda c: c["values"].__setitem__("podDisruptionBudget", {"enabled": False}),
    "INF-HPA": lambda c: c["values"].__setitem__("autoscaling", {"enabled": False}),
    "INF-RES": lambda c: c["values"].__setitem__("resources", {}),
    "INF-PROBES": lambda c: c["values"].__setitem__("probes", {}),
    "SEC-TLS": lambda c: c["values"].__setitem__("ingress", {"tls": {"enabled": False}}),
    "OBS-TELEMETRY": lambda c: c["values"].__setitem__("otel", {"enabled": False}),
    "INF-DR": lambda c: c["infra"].__setitem__("secondary_region", None),
    "INF-DB-HA": lambda c: c["infra"]["db"].__setitem__("multi_az", False),
    "INF-DB-BACKUP": lambda c: c["infra"]["db"].__setitem__("restore_tested", False),
    "AGT-PROMPT-AB": lambda c: c["agent"].__setitem__("prompt_versions_compared", False),
    "AGT-EVAL-GATE": lambda c: (c["agent"].__setitem__("eval_in_ci", False), c["values"]["ci"].__setitem__("evalGates", [])),
    "AGT-CKPT": lambda c: c["values"].__setitem__("checkpointer", {"type": "memory"}),
    "SEC-SECRETS": lambda c: c["values"]["env"].__setitem__("DB_PASSWORD", "hunter2-example"),
    "INF-ZONES": lambda c: (c["infra"].__setitem__("node_pool_zones", 1), c["values"].__setitem__("topologySpreadConstraints", [])),
    "AGT-TOOL-ERR": lambda c: c["tk"].update(tool_err=0.15, handled=False),
    "AGT-RAG": lambda c: c["tk"].update(empty_retrieval=0.3),
    "AGT-LOOP": lambda c: c["tk"].update(loops=0.1),
    "AGT-LATENCY": lambda c: c["tk"].update(base_ms=30000),
}
BLOCKING = {"INF-ZONES"}


def _variant(i: int, rng: random.Random) -> dict[str, Any]:
    k = rng.choice([1, 2, 2, 3])
    ids = rng.sample(sorted(MUTATIONS), k)
    c = {"id": f"case{i:02d}", "values": good_values("case"), "infra": good_infra(), "agent": good_agent(),
         "traces": make_traces(100 + i), "seed": 100 + i, "tk": {}, "notes": []}
    for m in ids:
        MUTATIONS[m](c)
    c["traces"] = make_traces(c["seed"], **c["tk"])
    return {**c, "labels": {"defects": sorted(ids), "blocked": bool(BLOCKING & set(ids))}}


def cases(n: int = 24) -> list[dict[str, Any]]:
    rng = random.Random(7)
    return [copy.deepcopy(c) for c in CUSTOMERS.values()] + [_variant(i, rng) for i in range(n)]


def run() -> dict[str, Any]:
    tp: dict[str, int] = dict.fromkeys(BY_ID, 0)
    fp = dict(tp)
    fn = dict(tp)
    decision_ok, wrong = 0, []
    cs = cases()
    for c in cs:
        found = {t["check"] for t in build_plan(c)["tasks"]}
        want = set(c["labels"]["defects"])
        for cid in BY_ID:
            tp[cid] += cid in found and cid in want
            fp[cid] += cid in found and cid not in want
            fn[cid] += cid not in found and cid in want
        g = generate(c)
        blocked = g["status"] == "blocked"
        if blocked == c["labels"]["blocked"] and (g["yaml"] is None) == blocked:
            decision_ok += 1
        else:
            wrong.append({"case": c["id"], "expected_blocked": c["labels"]["blocked"], "got": g["status"]})
        if found != want:
            wrong.append({"case": c["id"], "missed": sorted(want - found), "invented": sorted(found - want)})
    rows = []
    for cid in BY_ID:
        p = tp[cid] / (tp[cid] + fp[cid]) if tp[cid] + fp[cid] else 1.0
        r = tp[cid] / (tp[cid] + fn[cid]) if tp[cid] + fn[cid] else 1.0
        rows.append({"check": cid, "seeded": tp[cid] + fn[cid], "precision": round(p, 3), "recall": round(r, 3)})
    micro_tp, micro_fp, micro_fn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    precision = micro_tp / (micro_tp + micro_fp)
    recall = micro_tp / (micro_tp + micro_fn)
    gate = {"min_precision": 0.95, "min_recall": 0.95, "min_decision_accuracy": 1.0}
    out = {
        "cases": len(cs), "seeded_defects": micro_tp + micro_fn,
        "precision": round(precision, 3), "recall": round(recall, 3),
        "decision_accuracy": round(decision_ok / len(cs), 3),
        "per_check": rows, "wrong": wrong, "gate": gate,
    }
    out["gate_passed"] = (precision >= gate["min_precision"] and recall >= gate["min_recall"]
                          and out["decision_accuracy"] >= gate["min_decision_accuracy"])
    return out


if __name__ == "__main__":
    r = run()
    print(f"cases={r['cases']} seeded={r['seeded_defects']} precision={r['precision']} recall={r['recall']} "
          f"decision_accuracy={r['decision_accuracy']} gate={'PASS' if r['gate_passed'] else 'FAIL'}")
    for row in r["per_check"]:
        print(f"  {row['check']:<15} seeded={row['seeded']:<3} P={row['precision']:.2f} R={row['recall']:.2f}")
    for w in r["wrong"]:
        print("  WRONG", w)
    raise SystemExit(0 if r["gate_passed"] else 1)
