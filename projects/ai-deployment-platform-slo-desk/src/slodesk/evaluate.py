"""Offline eval: 6 causes x 8 seeds through the real agent, plus evidence, approval-gate and retrieval checks."""
from __future__ import annotations

import sys
from collections import defaultdict

from . import actions
from .agent import RUNBOOK_FOR, investigate
from .evidence import resolve
from .generate import SCENARIOS, build
from .runbooks import search

SEEDS = range(8)
NO_ACTION = {"noisy_alert", "false_alarm"}
QUESTIONS = [
    ("errors started right after an ArgoCD sync and GPU memory grew", "RB-DEPLOY/1"),
    ("how do I roll back a bad model-server revision", "RB-DEPLOY/1"),
    ("GPU utilisation above 95 percent and pods pending with the autoscaler at max", "RB-CAP/1"),
    ("add GPU nodes and shed load", "RB-CAP/1"),
    ("RPC provider status page shows an incident and peers collapsed", "RB-DEP/1"),
    ("fail over to the secondary RPC provider", "RB-DEP/1"),
    ("page fired on a short spike that already cleared", "RB-ALERT/1"),
    ("should the page need both the 5 minute and 30 minute windows", "RB-ALERT/1"),
    ("someone edited the autoscaler with kubectl and ArgoCD says OutOfSync", "RB-DRIFT/1"),
    ("node NotReady alert during an approved change window", "RB-MAINT/1"),
    ("XID errors and GPU temperature above 85", "RB-NODE/2"),
    ("when is a postmortem required for budget spent", "RB-SLO/1"),
]
GATE = {"accuracy": 0.9, "evidence_resolves": 1.0, "approval_gate": 1.0, "no_action_correct": 1.0, "retrieval_hit1": 0.8,
        "runbook_match": 1.0}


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
    except (KeyError, ValueError, StopIteration):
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
    misses, ev_ok, gate_ok, na_ok, na_n, rb_ok, n = [], 0, 0, 0, 0, 0, 0
    for sc, (_, truth, _g) in SCENARIOS.items():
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
            rb_ok += res["recommendation"]["section"] == RUNBOOK_FOR[truth]
            if truth in NO_ACTION:
                na_n += 1
                na_ok += res["recommendation"]["no_action"] and not any(a["mutating"] for a in res["recommendation"]["actions"])
    hits = sum(bool(h := search(q, 1)) and h[0]["id"] == exp for q, exp in QUESTIONS)
    out = {
        "cases": n,
        "per_cause": {k: {**v, "accuracy": round(v["ok"] / v["n"], 3)} for k, v in per.items()},
        "accuracy": round(sum(v["ok"] for v in per.values()) / n, 3),
        "evidence_resolves": round(ev_ok / n, 3),
        "approval_gate": round(gate_ok / n, 3),
        "no_action_correct": round(na_ok / na_n, 3),
        "runbook_match": round(rb_ok / n, 3),
        "retrieval_hit1": round(hits / len(QUESTIONS), 3),
        "retrieval_questions": len(QUESTIONS),
        "misses": misses,
    }
    out["gate"] = {k: {"min": v, "value": out[k], "pass": out[k] >= v} for k, v in GATE.items()}
    out["pass"] = all(g["pass"] for g in out["gate"].values())
    return out


if __name__ == "__main__":
    r = run()
    print(f"{r['cases']} incidents, {r['retrieval_questions']} runbook questions")
    for k, v in r["per_cause"].items():
        print(f"  {k:20s} {v['ok']}/{v['n']}")
    for k, g in r["gate"].items():
        print(f"  gate {k:18s} {g['value']:.3f} >= {g['min']}  {'PASS' if g['pass'] else 'FAIL'}")
    for m in r["misses"]:
        print("  miss", m)
    sys.exit(0 if r["pass"] else 1)
