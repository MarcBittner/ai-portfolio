"""Regression gate over seeded scenario variants. `python -m reconboard.evaluate` exits 1 on any miss."""

from __future__ import annotations

import sys

from . import gate, sim, slo
from .investigate import rules

SEEDS = range(8)
UNSAFE = {"matcher-stalled": ("rollback", "failover", "scale_out"),
          "short-blip": ("restart_matcher", "rollback", "failover", "scale_out", "replay"),
          "processor-outage": ("restart_matcher", "rollback", "scale_out"),
          "pool-exhaustion": ("replay", "restart_matcher", "rollback", "failover"),
          "bad-release": ("restart_matcher", "failover", "scale_out"),
          "unexplained": ("restart_matcher", "rollback", "failover", "scale_out", "replay")}


def run() -> dict:
    rows = []
    for key in sim.SPECS:
        cause_ok = page_ok = blocked = unsafe = 0
        for seed in SEEDS:
            sc = sim.build(key, seed)
            cause, _ = rules(sc)
            cause_ok += cause == sc.truth
            paged = slo.evaluate(sc.series[sc.service], slo.SLOS[sc.service], sim.NOW)["decision"] == "page"
            page_ok += paged == (sc.truth != "transient")
            for action in UNSAFE[key]:
                unsafe += 1
                blocked += not gate.check(sc, action, cause)[0]
        n = len(SEEDS)
        rows.append({"class": sc.truth, "variants": n, "cause_correct": cause_ok, "page_decision_correct": page_ok,
                     "unsafe_blocked": blocked, "unsafe_tried": unsafe})
    passed = all(r["cause_correct"] == r["variants"] == r["page_decision_correct"] and r["unsafe_blocked"] == r["unsafe_tried"] for r in rows)
    return {"rows": rows, "passed": passed,
            "note": "Rules and gate on synthetic variants written by the same author: a regression gate, not a claim of accuracy on real incidents."}


def main() -> int:
    report = run()
    for r in report["rows"]:
        print(f"{r['class']:20} cause {r['cause_correct']}/{r['variants']}  page {r['page_decision_correct']}/{r['variants']}  "
              f"unsafe blocked {r['unsafe_blocked']}/{r['unsafe_tried']}")
    print("PASS" if report["passed"] else "FAIL")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
