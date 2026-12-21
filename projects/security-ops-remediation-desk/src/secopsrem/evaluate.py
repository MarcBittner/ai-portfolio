"""Offline eval: score every alert on six seeded fleets against the answer key, compare with a vendor-severity baseline. No model involved."""

import hashlib
import json

from secopsrem import fleet, policy, triage

SEEDS = [1, 2, 3, 4, 5, 6]
GATE = {"attack_recall": 0.8, "false_escalations": 0, "benign_closed": 0.85}
ESCALATE = {"contain", "investigate"}


def run() -> dict:
    per: dict[str, dict] = {}
    base_fp = base_tp = base_total_attack = alerts_total = 0
    for seed in SEEDS:
        fl = fleet.get(seed)
        by_id = {a["id"]: a for a in fl.alerts}
        for c in triage.cases(fl):
            label = "attack" if "attack" in c["labels"] else "benign"
            kind = c["kinds"][c["labels"].index(label)]
            k = per.setdefault(kind, {"label": label, "n": 0, "escalated": 0, "closed": 0, "contain": 0, "needs_info": 0})
            k["n"] += 1
            k["escalated"] += c["verdict"] in ESCALATE
            k["closed"] += c["verdict"] == "close"
            k["contain"] += c["verdict"] == "contain"
            k["needs_info"] += c["verdict"] == "needs_info"
            alerts_total += 1
            hi = any(by_id[i]["vendor_severity"] in ("high", "medium") for i in c["alerts"])
            if label == "attack":
                base_total_attack += 1
                base_tp += hi
            else:
                base_fp += hi
    atk = [v for v in per.values() if v["label"] == "attack"]
    ben = [v for v in per.values() if v["label"] == "benign"]
    n_atk, found = sum(v["n"] for v in atk), sum(v["escalated"] for v in atk)
    n_ben = sum(v["n"] for v in ben)
    fp, closed = sum(v["escalated"] for v in ben), sum(v["closed"] for v in ben)
    out = {
        "seeds": SEEDS, "cases": alerts_total, "gate": GATE, "per_kind": per,
        "triage": {"attack_recall": round(found / n_atk, 3), "attacks": n_atk, "found": found, "false_escalations": fp,
                   "benign": n_ben, "benign_closed": round(closed / n_ben, 3), "needs_info": sum(v["needs_info"] for v in per.values())},
        "baseline": {"rule": "escalate when vendor severity is medium or high", "attack_recall": round(base_tp / base_total_attack, 3),
                     "false_escalations": base_fp, "benign": n_ben},
    }
    guard_cases = [{"name": "x", "platform": "any", "depts": "all", "mode": "block", "block_unsigned": ["downloads"], "rings": ["broad"]},
                   {"name": "x", "platform": "any", "depts": "all", "mode": "block", "block_unsigned": ["usb"], "rings": ["canary"]},
                   {"name": "x", "platform": "any", "depts": "all", "mode": "block", "rings": ["canary"]}]
    out["policy_guards"] = {"refused": sum(bool(policy.validate(g)) for g in guard_cases), "of": len(guard_cases)}
    fl = fleet.get(7)
    roll = {s["id"]: policy.rollout(s["policy"], fl)["status"] for s in policy.SAMPLES[:3]}
    out["rollouts"] = roll
    t = triage.cases(fl)[0]
    bad = [f"{n} hosts are compromised" for n in (999, 4242, 77)]
    out["note_check"] = {"caught": sum(not triage.verify(x, t)["passed"] for x in bad), "of": len(bad)}
    out["gate_passed"] = (out["triage"]["attack_recall"] >= GATE["attack_recall"] and fp <= GATE["false_escalations"]
                          and out["triage"]["benign_closed"] >= GATE["benign_closed"] and out["policy_guards"]["refused"] == len(guard_cases)
                          and out["note_check"]["caught"] == len(bad) and roll["downloads"] == "rolled_back" and roll["launchagents"] == "completed")
    out["digest"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:12]
    return out


if __name__ == "__main__":
    r = run()
    print(r["triage"], r["baseline"], r["rollouts"], r["policy_guards"], r["note_check"], "gate", "PASS" if r["gate_passed"] else "FAIL", r["digest"])
    raise SystemExit(0 if r["gate_passed"] else 1)
