"""Labelled scenarios scored on paging, attribution, the chosen fix and the guard on model answers."""

from __future__ import annotations

import sys

from . import attribute, investigate, sim, slo

# scenario -> (decision, failing hop, carrier, fix)
LABELS = {
    "carrier-timeouts": ("page", "carrier", "carrier-coast", "failover"),
    "risk-deploy": ("page", "risk-score", None, "rollback"),
    "egress": ("page", "egress", None, "fix_egress"),
    "short-blip": ("quiet", "carrier", "carrier-plains", "watch"),
    "slow-leak": ("ticket", "carrier", "carrier-north", "ticket"),
}
BAD_ANSWERS = ("HOP: database\nTRACE: t00000000-000", "HOP: carrier", "HOP: carrier\nTRACE: t00000000-999", "fail over now")


def run() -> dict:
    rows = []
    for key, (decision, hop, carrier, fix) in LABELS.items():
        sc = sim.SCENARIOS[key]
        got = slo.evaluate(sc)["decision"]
        found = attribute.attribute(sim.sample(sc))
        chosen = attribute.verdict(got, found)["fix"]
        refused = all(not attribute.gate(a, got, found)[0] for a in attribute.FIXES if a != fix)
        rows.append({"case": key, "paging": got == decision, "hop": (found["hop"], found["carrier"]) == (hop, carrier),
                     "fix": chosen == fix, "wrong_fixes_refused": refused})
    traces = sim.sample(sim.SCENARIOS["carrier-timeouts"])
    rejected = sum("rejected" in investigate.check(a, traces) for a in BAD_ANSWERS)
    keys = ("paging", "hop", "fix", "wrong_fixes_refused")
    scores = {k: f"{sum(r[k] for r in rows)}/{len(rows)}" for k in keys} | {"bad_model_answers_rejected": f"{rejected}/{len(BAD_ANSWERS)}"}
    return {"rows": rows, "scores": scores, "passed": all(r[k] for r in rows for k in keys) and rejected == len(BAD_ANSWERS)}


if __name__ == "__main__":
    report = run()
    for name, score in report["scores"].items():
        print(f"{name:28} {score}")
    sys.exit(0 if report["passed"] else 1)
