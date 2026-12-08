"""Offline eval: root-cause accuracy over the six seeded incidents plus generated variants (other
seed, onset, region, magnitude, a distractor deploy) and weak-evidence cases that must escalate.
Run: python -m rangerel.evaluate"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from typing import Any

from . import actions, agent, telemetry

RUNBOOK_ACTION = {"bad_image": "rollback_image", "quota_exhausted": "raise_quota", "provider_outage": "failover_zone",
                  "config_drift": "reapply_terraform", "noisy_alert": "tune_alert", "false_alarm": None}
SCALE = {"quota_exhausted": (0.95, 1.4)}
GATE = {"accuracy": 0.95, "evidence": 1.0, "no_action": 1.0, "retrieval": 0.9, "escalate": 0.95}


def _cases(per_class: int) -> list[tuple[str, str | None, telemetry.Incident]]:
    out: list[tuple[str, str | None, telemetry.Incident]] = [(c, c, i) for c, i in telemetry.seeded().items()]
    rng = random.Random(7)
    for cls in telemetry.CLASSES:
        lo, hi = SCALE.get(cls, (0.8, 1.4))
        for k in range(per_class):
            inc = telemetry.build(f"{cls}-{k}", cls, seed=rng.randint(1, 10**6), t0=rng.randint(58, 85),
                                  region=rng.choice(telemetry.REGIONS), scale=rng.uniform(lo, hi), confound=rng.choice([None, "other", "same"]))
            out.append((cls, cls, inc))
    for k in range(per_class // 2):
        inc = telemetry.build(f"weak-{k}", "quota_exhausted", seed=900 + k, t0=rng.randint(58, 85), scale=0.5)
        if inc.alert["fired_at"] is not None:
            out.append(("escalate", None, inc))
    return out


def run(per_class: int = 12) -> dict[str, Any]:
    per: dict[str, Counter] = {}
    misses, conf = [], Counter()
    ev_ok = ev_n = ret_ok = ret_n = na_ok = na_n = 0
    for label, want, inc in _cases(per_class):
        inv = agent.investigate(inc)
        got = inv["root_cause"]
        c = per.setdefault(label, Counter())
        c["n"] += 1
        c["ok"] += got == want
        conf[(label, got or "escalate")] += 1
        if got != want:
            misses.append({"case": inc.key, "want": want, "got": got})
        if got:
            ids = {e["id"] for e in inv["evidence"]}
            ev_n += 1
            ev_ok += bool(inv["cites"]) and set(inv["cites"]) <= ids
            ret_n += 1
            top = inv["recommendations"][0] if inv["recommendations"] else None
            ret_ok += top is not None and top["action"] == RUNBOOK_ACTION[got] and (top["action"] in actions.CATALOG or got == "false_alarm")
        if label == "false_alarm":
            na_n += 1
            na_ok += inv["verdict"] == "no_action" and not any(r["mutating"] for r in inv["recommendations"])
    classes = {k: {"n": v["n"], "correct": v["ok"], "accuracy": round(v["ok"] / v["n"], 3)} for k, v in per.items()}
    m = {"accuracy": min(v["accuracy"] for k, v in classes.items() if k != "escalate"),
         "evidence": round(ev_ok / ev_n, 3), "no_action": round(na_ok / na_n, 3),
         "retrieval": round(ret_ok / ret_n, 3), "escalate": classes.get("escalate", {"accuracy": 1.0})["accuracy"]}
    return {"cases": sum(v["n"] for v in classes.values()), "classes": classes, "metrics": m, "gate": GATE,
            "passed": all(m[k] >= GATE[k] for k in GATE), "misses": misses[:10],
            "note": "Generators were written alongside the tests: a regression guard, not a benchmark."}


if __name__ == "__main__":
    r = run()
    print(f"{'class':20}{'n':>4}{'correct':>9}{'accuracy':>10}")
    for k, v in r["classes"].items():
        print(f"{k:20}{v['n']:>4}{v['correct']:>9}{v['accuracy']:>10}")
    print(json.dumps(r["metrics"]), "gate", json.dumps(r["gate"]))
    print("PASS" if r["passed"] else "FAIL", r["misses"])
    sys.exit(0 if r["passed"] else 1)
