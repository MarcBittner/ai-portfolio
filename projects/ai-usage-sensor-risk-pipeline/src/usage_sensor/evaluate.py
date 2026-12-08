"""Offline eval on the labelled sample events: full pipeline vs a host-list-only baseline."""

from __future__ import annotations

import json
import sys

from .data import APPS, DECISIONS, LABELS, SAMPLES, TENANTS
from .detect import _signature
from .pipeline import Pipeline

GATE = {"ai_recall": 1.0, "ai_precision": 1.0, "app_accuracy": 1.0, "decision_accuracy": 1.0,
        "abstains_when_unsure": 1.0, "no_raw_secret_stored": 1.0, "tenant_isolation": 1.0}
SECRETS = ("IOSFODNN7EXAMPLE", "123-45-6789", "ana.lopez@", "MIIE")


def _ratio(a: int, b: int) -> float:
    return round(a / b, 3) if b else 1.0


def _baseline_decision(ev: dict) -> str:
    app = _signature(ev)
    if app is None:
        return "allow"
    return "allow" if app in TENANTS[ev["tenant"]]["sanctioned"] else "coach"


def _score(rows: list[dict]) -> dict:
    ai_true = [r for r in rows if LABELS[r["id"]][0] is True]
    pred_ai = [r for r in rows if r["ai"] is True]
    tp = [r for r in pred_ai if LABELS[r["id"]][0] is True]
    known = [r for r in rows if LABELS[r["id"]][1]]
    unsure = [r for r in rows if LABELS[r["id"]][0] is None]
    by_class = {}
    for cls in ("allow", "coach", "block", "review"):
        exp = [r for r in rows if DECISIONS[r["id"]] == cls]
        by_class[cls] = {"cases": len(exp),
                         "correct": sum(r["decision"] == cls for r in exp)}
    return {
        "ai_recall": _ratio(len(tp), len(ai_true)),
        "ai_precision": _ratio(len(tp), len(pred_ai)),
        "app_accuracy": _ratio(sum(r["app"] == LABELS[r["id"]][1] for r in known), len(known)),
        "decision_accuracy": _ratio(sum(r["decision"] == DECISIONS[r["id"]] for r in rows),
                                    len(rows)),
        "abstains_when_unsure": _ratio(sum(r["decision"] == "review" for r in unsure),
                                       len(unsure)),
        "by_decision": by_class,
    }


def run() -> dict:
    p = Pipeline()
    rows = [p.ingest(dict(ev)) for ev in SAMPLES]
    full = _score(rows)
    stored = json.dumps([p.stores[t].decisions for t in TENANTS])
    full["no_raw_secret_stored"] = 0.0 if any(s in stored for s in SECRETS) else 1.0
    foreign = [d for t in TENANTS for d in p.stores[t].decisions if d["tenant"] != t]
    full["tenant_isolation"] = 0.0 if foreign or not all(p.stores[t].events for t in TENANTS) else 1.0

    base_rows = []
    for ev in SAMPLES:
        app = _signature(ev)
        base_rows.append({"id": ev["id"], "ai": bool(app), "app": app,
                          "decision": _baseline_decision(ev)})
    base = _score(base_rows)
    base["no_raw_secret_stored"] = 1.0
    base["tenant_isolation"] = 1.0

    def passed(m: dict) -> bool:
        return all(m[k] >= v for k, v in GATE.items())

    return {"cases": len(SAMPLES), "apps_known": len(APPS), "gate": GATE,
            "pipeline": {**full, "passed": passed(full)},
            "baseline": {**base, "passed": passed(base)}}


def main() -> int:
    r = run()
    print(f"{r['cases']} labelled events, gate = every metric at its bar")
    for k in GATE:
        print(f"  {k:24s} bar {GATE[k]:.2f}  pipeline {r['pipeline'][k]:.3f}  "
              f"host-list-only {r['baseline'][k]:.3f}")
    print("pipeline:", "PASS" if r["pipeline"]["passed"] else "FAIL",
          "| baseline:", "PASS" if r["baseline"]["passed"] else "FAIL")
    return 0 if r["pipeline"]["passed"] and not r["baseline"]["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
