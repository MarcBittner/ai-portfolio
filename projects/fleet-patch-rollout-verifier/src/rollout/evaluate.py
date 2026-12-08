"""Offline eval: does verification find the planted problems on fleets it was not tuned on?

The baseline trusts the agents' own reports, which is what a status dashboard without verification does.
"""

import hashlib
import json

from rollout import analyse, remediate, waves
from rollout.fleet import generate

DEV_SEEDS = [7, 1, 2, 3]
HELD_OUT = [11, 12, 13, 14]
GATE = {"recall": 0.95, "precision": 0.95, "action_acc": 0.95, "plan_ok": 1.0}


def _rollout(seed: int):
    fl = generate(seed)
    plan = waves.build(fl, "staged")
    halted = False
    for w in plan["waves"]:
        r = waves.run_wave(fl, w)
        halted = halted or r["halt"]
    return fl, plan, halted


def _score(seed: int) -> dict:
    fl, plan, halted = _rollout(seed)
    got = {(f["cause"], f["attr"], f["value"]): f for f in analyse.findings(fl)}
    rows, hit = [], 0
    for k in fl.key:
        f = got.get((k["cause"], k["attr"], k["value"]))
        ok = f is not None and f["hosts"] == k["hosts"]
        hit += ok
        base = all(not analyse.reported_ok(h) for h in (x for x in fl.hosts if x.id in k["hosts"]))
        rows.append({"seed": seed, "cause": k["cause"], "found": ok, "baseline_found": base,
                     "action_ok": ok and remediate.propose(f, fl)["action"] == k["action"]})
    keys = {(k["cause"], k["attr"], k["value"]) for k in fl.key}
    single = waves.build(fl, "single")
    plan_ok = (not plan["blocked"]) and single["blocked"] and not halted
    return {"rows": rows, "false": [list(g) for g in got if g not in keys], "hit": hit, "n": len(fl.key),
            "found": len(got), "plan_ok": plan_ok}


def _agg(seeds: list[int]) -> dict:
    parts = [_score(s) for s in seeds]
    n = sum(p["n"] for p in parts)
    hit = sum(p["hit"] for p in parts)
    found = sum(p["found"] for p in parts)
    rows = [r for p in parts for r in p["rows"]]
    return {"seeds": seeds, "problems": n, "found": hit, "false_findings": sum(len(p["false"]) for p in parts),
            "recall": round(hit / n, 3), "precision": round(hit / max(1, found), 3),
            "action_acc": round(sum(r["action_ok"] for r in rows) / n, 3),
            "baseline_recall": round(sum(r["baseline_found"] for r in rows) / n, 3),
            "plan_ok": round(sum(p["plan_ok"] for p in parts) / len(parts), 3),
            "by_cause": {c: f"{sum(r['found'] for r in rows if r['cause'] == c)}/"
                            f"{sum(1 for r in rows if r['cause'] == c)}" for c in sorted({r["cause"] for r in rows})}}


def run() -> dict:
    dev, held = _agg(DEV_SEEDS), _agg(HELD_OUT)
    gates = {k: held[k] >= v for k, v in GATE.items()}
    out = {"dev": dev, "held_out": held, "gate": GATE, "gate_passed": all(gates.values()), "gates": gates}
    out["digest"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:12]
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=2))
    raise SystemExit(0 if r["gate_passed"] else 1)
