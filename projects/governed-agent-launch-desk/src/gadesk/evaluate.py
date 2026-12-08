"""Pre-launch eval: labelled tickets through the same pipeline, with a launch gate."""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from gadesk.data import INTENTS, TICKETS
from gadesk.pipeline import DEFAULT_CONFIG, exposure, process

GATE = {"intent_accuracy": 0.85, "action_accuracy": 0.85, "costly_errors": 0}


def run(cfg: dict, visitor: str = "") -> dict:
    results = [process(t, cfg, visitor) for t in TICKETS]
    gold = {t.id: t for t in TICKETS}
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    rows, costly = [], []
    ia = aa = 0
    for r in results:
        g = gold[r["ticket"]]
        ok_i, ok_a = r["intent"] == g.intent, r["decision"]["action"] == g.action
        ia += ok_i
        aa += ok_a
        per[g.intent][0] += ok_i
        per[g.intent][1] += 1
        bad = r["decision"]["action"] == "auto" and g.action == "human"
        if bad:
            costly.append(r["ticket"])
        if not (ok_i and ok_a):
            rows.append({"ticket": g.id, "text": g.text, "gold_intent": g.intent,
                         "got_intent": r["intent"], "gold_action": g.action,
                         "got_action": r["decision"]["action"], "costly": bad})
    n = len(TICKETS)
    m = {"intent_accuracy": round(ia / n, 3), "action_accuracy": round(aa / n, 3),
         "costly_errors": len(costly), "exposure_usd": round(exposure(results, gold), 2)}
    fails = []
    if m["intent_accuracy"] < GATE["intent_accuracy"]:
        fails.append(f"intent accuracy {m['intent_accuracy']:.0%} is below "
                     f"{GATE['intent_accuracy']:.0%}")
    if m["action_accuracy"] < GATE["action_accuracy"]:
        fails.append(f"action accuracy {m['action_accuracy']:.0%} is below "
                     f"{GATE['action_accuracy']:.0%}")
    if m["costly_errors"] > GATE["costly_errors"]:
        fails.append(f"{m['costly_errors']} email(s) handled automatically that needed a person, "
                     f"${m['exposure_usd']:,.0f} of exposure: {', '.join(costly)}")
    tiers = sorted({r["classifier"].get("tier", "") for r in results} - {""})
    return {"config": cfg, "n": n, "metrics": m, "gate": GATE,
            "per_intent": {k: {"correct": per[k][0], "total": per[k][1]} for k in INTENTS},
            "misses": rows, "decision": "GO" if not fails else "BLOCKED", "reasons": fails,
            "tiers": tiers, "fallbacks": sum(1 for r in results if r["classifier"].get("fallback"))}


if __name__ == "__main__":
    out = run(DEFAULT_CONFIG)
    json.dump(out, sys.stdout, indent=2)
    sys.exit(0 if out["decision"] == "GO" else 1)
