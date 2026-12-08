"""Offline eval: 6 causes x 8 seeds through the real agent, plus evidence, approval-gate, runbook, cost-model,
reconciliation and noise-stress checks."""
from __future__ import annotations

import sys
from collections import defaultdict

from . import actions
from .agent import investigate
from .evidence import resolve
from .generate import NO_ACTION, SCENARIOS, build
from .retrieve import search

SEEDS = range(8)
STRESS_SEEDS = range(100, 104)
STRESS_NOISE = 8.0
QUESTIONS = [
    ("receive power falling and frame errors rising on an uplink", "FAB-OPT/4.1"),
    ("how do we measure fabric reliability and lost GPU hours", "FAB-GEN/2.1"),
    ("link flapping repeatedly on a node cable", "FAB-FLAP/4.1"),
    ("one uplink saturated while the other uplink is idle", "FAB-ECMP/4.1"),
    ("pfc pause frames above limit", "FAB-ECMP/3.2"),
    ("errors on every port after a firmware push", "FAB-FW/4.1"),
    ("when is a rollout wave verified", "FAB-FW/4.2"),
    ("lldp shows a node at a different port than netbox", "FAB-CABLE/4.1"),
    ("netbox cable change needs a work order", "FAB-CABLE/4.2"),
    ("light loss on a link inside an approved maintenance window", "FAB-MAINT/4.1"),
    ("link still down after the maintenance window", "FAB-MAINT/4.2"),
    ("optical receive power limit in dbm", "FAB-OPT/3.1"),
]
GATE = {"accuracy": 0.9, "evidence_resolves": 1.0, "approval_gate": 1.0, "no_action_correct": 1.0,
        "retrieval_hit1": 0.8, "lost_hours_within_15pct": 0.95, "reconcile_precision": 1.0, "reconcile_recall": 1.0,
        "stress_confident_wrong": 0.0}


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


def _lost_ok(inc: dict, res: dict) -> bool:
    truth, est = inc["truth_lost_gpu_hours"], res["impact"]["lost_gpu_hours"]
    return abs(est - truth) <= max(0.15 * truth, 0.1)


def run() -> dict:
    per = defaultdict(lambda: {"n": 0, "ok": 0})
    misses, ev_ok, gate_ok, na_ok, na_n, lost_ok = [], 0, 0, 0, 0, 0
    tp = fp = fn = 0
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
            lost_ok += _lost_ok(inc, res)
            flagged = {d["id"] for d in inc["topology"]["diff"] if not d["expected"]}
            want = set(inc["truth_drift"])
            tp += len(flagged & want)
            fp += len(flagged - want)
            fn += len(want - flagged)
            if truth in NO_ACTION:
                na_n += 1
                na_ok += res["recommendation"]["no_action"] and not any(a["mutating"] for a in res["recommendation"]["actions"])
    hits = sum(bool(search(q, 1)) and search(q, 1)[0]["id"] == exp for q, exp in QUESTIONS)
    stress = {"cases": 0, "correct": 0, "escalated": 0, "confident_wrong": 0}
    for sc, (_, truth) in SCENARIOS.items():
        for seed in STRESS_SEEDS:
            got = investigate(build(sc, seed, STRESS_NOISE))["conclusion"]["cause"]
            stress["cases"] += 1
            stress["correct"] += got == truth
            stress["escalated"] += got == "inconclusive"
            stress["confident_wrong"] += got not in (truth, "inconclusive")
    out = {
        "cases": n,
        "per_cause": {k: {**v, "accuracy": round(v["ok"] / v["n"], 3)} for k, v in per.items()},
        "accuracy": round(sum(v["ok"] for v in per.values()) / n, 3),
        "evidence_resolves": round(ev_ok / n, 3),
        "approval_gate": round(gate_ok / n, 3),
        "no_action_correct": round(na_ok / na_n, 3),
        "retrieval_hit1": round(hits / len(QUESTIONS), 3),
        "retrieval_questions": len(QUESTIONS),
        "lost_hours_within_15pct": round(lost_ok / n, 3),
        "reconcile_precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "reconcile_recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
        "stress": {**stress, "noise": STRESS_NOISE},
        "stress_confident_wrong": stress["confident_wrong"],
        "misses": misses,
    }
    out["gate"] = {k: {"min": v, "value": out[k], "pass": out[k] <= v if k == "stress_confident_wrong" else out[k] >= v,
                       "direction": "max" if k == "stress_confident_wrong" else "min"} for k, v in GATE.items()}
    out["pass"] = all(g["pass"] for g in out["gate"].values())
    return out


if __name__ == "__main__":
    r = run()
    print(f"{r['cases']} incidents, {r['retrieval_questions']} runbook questions, {r['stress']['cases']} stress cases")
    for k, v in r["per_cause"].items():
        print(f"  {k:22s} {v['ok']}/{v['n']}")
    for k, g in r["gate"].items():
        print(f"  gate {k:26s} {g['value']:.3f} {'<=' if g['direction'] == 'max' else '>='} {g['min']}  "
              f"{'PASS' if g['pass'] else 'FAIL'}")
    print(f"  stress (noise x{r['stress']['noise']}): {r['stress']['correct']} correct, "
          f"{r['stress']['escalated']} escalated, {r['stress']['confident_wrong']} confident wrong")
    for m in r["misses"]:
        print("  miss", m)
    sys.exit(0 if r["pass"] else 1)
