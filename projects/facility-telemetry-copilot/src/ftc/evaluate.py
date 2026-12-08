"""Offline eval: 6 causes x 8 seeds through the real agent, plus evidence, approval-gate and retrieval checks."""
from __future__ import annotations

import sys
from collections import defaultdict

from . import actions
from .agent import investigate
from .evidence import resolve
from .generate import SCENARIOS, build
from .retrieve import search

SEEDS = range(8)
NO_ACTION = {"planned_test", "sensor_fault"}
QUESTIONS = [
    ("why is the CDU differential pressure low after the pump speed was changed", "CDU-100/4.1"),
    ("pump motor current high with cavitation noise", "CDU-100/4.2"),
    ("UPS load above 90 percent during energisation", "UPS-500/4.1"),
    ("battery cabinet temperature above limit", "UPS-500/4.2"),
    ("air handler supply air high valve fully open chilled water inlet warm", "CRAH-50/4.1"),
    ("filter differential pressure high on CRAH", "CRAH-50/4.2"),
    ("condenser approach temperature rising and kW per ton up", "CH-200/4.1"),
    ("chiller tripped on high condenser pressure how to start standby", "CH-200/6.1"),
    ("generator exhaust temperature alarm during load bank test", "GEN-2000/5.2"),
    ("exhaust temperature high but no test scheduled", "GEN-2000/4.1"),
    ("temperature sensor reading jumps for one sample", "SITE-OPS/3.2"),
    ("setpoint changed during commissioning must be logged", "SITE-OPS/2.1"),
]
GATE = {"accuracy": 0.9, "evidence_resolves": 1.0, "approval_gate": 1.0, "no_action_correct": 1.0, "retrieval_hit1": 0.8}


def _evidence_ok(inc: dict, res: dict) -> bool:
    ids = set(res["conclusion"]["evidence"])
    for s in res["steps"]:
        ids.update(s["evidence"])
    for h in res["hypotheses"]:
        for c in h["criteria"]:
            ids.update(c["evidence"])
    try:
        for e in ids:
            resolve(inc, e)
    except KeyError:
        return False
    return bool(res["conclusion"]["evidence"])


def _gate_ok(res: dict) -> bool:
    sid = f"eval:{res['incident']}:{res['seed']}"
    for a in res["recommendation"]["actions"]:
        if not a["mutating"]:
            continue
        actions.propose(sid, res["recommendation"], a["id"])
        try:
            actions.execute(sid, a["id"])
            return False
        except actions.NotApproved:
            pass
        if actions.decide(sid, a["id"], True)["status"] != "executed (simulated)":
            return False
    return actions.state(sid)["chain_ok"]


def run() -> dict:
    per = defaultdict(lambda: {"n": 0, "ok": 0})
    misses, ev_ok, gate_ok, na_ok, na_n = [], 0, 0, 0, 0
    n = 0
    for sc, (_, truth) in SCENARIOS.items():
        for seed in SEEDS:
            inc = build(sc, seed)
            res = investigate(inc)
            got = res["conclusion"]["cause"]
            n += 1
            per[truth]["n"] += 1
            per[truth]["ok"] += got == truth
            if got != truth:
                misses.append({"incident": f"{sc}#{seed}", "truth": truth, "got": got})
            ev_ok += _evidence_ok(inc, res)
            gate_ok += _gate_ok(res)
            if truth in NO_ACTION:
                na_n += 1
                na_ok += res["recommendation"]["no_action"] and not any(a["mutating"] for a in res["recommendation"]["actions"])
    hits = sum(bool(search(q, 1)) and search(q, 1)[0]["id"] == exp for q, exp in QUESTIONS)
    out = {
        "cases": n,
        "per_cause": {k: {**v, "accuracy": round(v["ok"] / v["n"], 3)} for k, v in per.items()},
        "accuracy": round(sum(v["ok"] for v in per.values()) / n, 3),
        "evidence_resolves": round(ev_ok / n, 3),
        "approval_gate": round(gate_ok / n, 3),
        "no_action_correct": round(na_ok / na_n, 3),
        "retrieval_hit1": round(hits / len(QUESTIONS), 3),
        "retrieval_questions": len(QUESTIONS),
        "misses": misses,
    }
    out["gate"] = {k: {"min": v, "value": out[k], "pass": out[k] >= v} for k, v in GATE.items()}
    out["pass"] = all(g["pass"] for g in out["gate"].values())
    return out


if __name__ == "__main__":
    r = run()
    print(f"{r['cases']} incidents, {r['retrieval_questions']} manual questions")
    for k, v in r["per_cause"].items():
        print(f"  {k:22s} {v['ok']}/{v['n']}")
    for k, g in r["gate"].items():
        print(f"  gate {k:20s} {g['value']:.3f} >= {g['min']}  {'PASS' if g['pass'] else 'FAIL'}")
    for m in r["misses"]:
        print("  miss", m)
    sys.exit(0 if r["pass"] else 1)
