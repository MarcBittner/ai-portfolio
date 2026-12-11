"""Offline eval. Tune on a training replay, score on a different held-out replay. No model involved."""

import hashlib
import json

from detlab import draft, rules, triage, tune
from detlab.telemetry import THREATS, generate

PAIRS = [(1, 11), (2, 12), (3, 13)]
GATE = {"precision": 0.9, "recall": 0.7}


def _agg(rows: list[dict]) -> dict:
    tp = sum(r["true_positive"] for r in rows)
    scored = sum(r["scored_alerts"] for r in rows)
    found, inc = sum(r["found"] for r in rows), sum(r["incidents"] for r in rows)
    return {"precision": round(tp / scored, 3) if scored else 0.0, "recall": round(found / inc, 3) if inc else 0.0,
            "alerts_per_day": round(sum(r["alerts"] for r in rows) / len(rows), 1), "incidents": inc, "found": found,
            "decoy_alerts": sum(r["decoy_alerts"] for r in rows), "noise_alerts": sum(r["noise_alerts"] for r in rows)}


def run() -> dict:
    per = {}
    for tid in THREATS:
        naive, tuned = [], []
        for tr, ho in PAIRS:
            rp_t, rp_h = generate(tr), generate(ho)
            first = draft.rule_based(tid)
            naive.append(rules.summary(rules.backtest(first, rp_h, tid)))
            final = tune.tune(first, tid, rp_t)["rule"]
            tuned.append(rules.summary(rules.backtest(final, rp_h, tid)))
        per[tid] = {"naive": _agg(naive), "tuned": _agg(tuned)}
    overall = {}
    for k in ("naive", "tuned"):
        inc = sum(per[t][k]["incidents"] for t in per)
        overall[k] = {"recall": round(sum(per[t][k]["found"] for t in per) / inc, 3),
                      "precision_mean": round(sum(per[t][k]["precision"] for t in per) / len(per), 3),
                      "alerts_per_day": round(sum(per[t][k]["alerts_per_day"] for t in per), 1),
                      "decoy_alerts": sum(per[t][k]["decoy_alerts"] for t in per)}
    refused = [
        {"source": "api_gw", "where": [{"field": "payload", "op": "eq", "value": "x"}], "group_by": "ip", "window_s": 600,
         "min_count": 3},
        {"source": "auth", "where": [{"field": "truth", "op": "ne", "value": ""}], "group_by": "ip", "window_s": 600,
         "min_count": 1},
        {"source": "auth", "where": [], "group_by": "ip", "window_s": 600, "min_count": 1},
        {"source": "nowhere", "where": [], "group_by": "ip", "window_s": 600, "min_count": 50},
        {"source": "auth", "where": [{"field": "actor", "op": "eq", "value": "x'; DROP TABLE events;--"}],
         "group_by": "ip", "window_s": 5, "min_count": 5},
    ]
    refused_ok = sum(bool(rules.validate(r)) for r in refused)
    good = rules.validate(draft.rule_based("signup_abuse"))
    bad_texts = [f"{n} events were seen" for n in (999, 4242, 7)]
    rp = generate(11)
    al = rules.run(draft.rule_based("signup_abuse"), rp)[0]
    f = triage.facts(al, rp, "signup_abuse")
    caught = sum(not triage.verify(t, f)["passed"] for t in bad_texts)
    gate = all(per[t]["tuned"]["precision"] >= GATE["precision"] and per[t]["tuned"]["recall"] >= GATE["recall"]
               for t in per) and refused_ok == len(refused) and not good and caught == len(bad_texts)
    out = {"pairs": PAIRS, "gate": GATE, "per_threat": per, "overall": overall,
           "guards": {"refused": refused_ok, "of": len(refused), "valid_rule_refused": bool(good)},
           "triage_verifier": {"caught": caught, "of": len(bad_texts)}, "gate_passed": gate}
    out["digest"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:12]
    return out


if __name__ == "__main__":
    r = run()
    for t, v in r["per_threat"].items():
        print(f"{t:22s} naive P{v['naive']['precision']} R{v['naive']['recall']}  tuned P{v['tuned']['precision']} "
              f"R{v['tuned']['recall']} alerts/day {v['tuned']['alerts_per_day']}")
    print(r["overall"], r["guards"], r["triage_verifier"], "gate", "PASS" if r["gate_passed"] else "FAIL", r["digest"])
    raise SystemExit(0 if r["gate_passed"] else 1)
