"""Offline eval: the analyser is scored against the fault the generator injected, over many seeds.

Ground truth is the injection (``Incident.truth``), not the analyser's output, so a rule
change that breaks localisation or attribution fails here.
"""

from __future__ import annotations

import sys

from . import actions, drafts
from .analyse import analyse
from .fixtures import KINDS, build

SEEDS = range(10)
FLOOR = 0.95
METRICS = ["node", "component", "attribution", "cause", "no_extra_findings", "blocked_option_blocked", "ticket"]


def score_case(kind: str, seed: int) -> dict[str, bool]:
    inc = build(kind, seed)
    a = analyse(inc)
    t = inc.truth
    fs = a["findings"]
    p = fs[0] if fs else None
    proposals = actions.propose(inc.id, inc.job["nodes"], p) if p else []
    bad = [x for x in proposals if not x.recommended]
    ticket = drafts.vendor_ticket(inc, a)
    return {
        "node": (p["node"] if p else None) == t["node"],
        "component": (p["component"] if p else None) == t["component"],
        "attribution": (p["attribution"] if p else "none") == t["attribution"],
        "cause": (p["cause"] if p else "healthy") == t["cause"],
        "no_extra_findings": len(fs) == (0 if kind == "healthy" else 1),
        "blocked_option_blocked": all(x.radius["blocked"] for x in bad),
        "ticket": (ticket is not None) == (t["attribution"] == "provider"),
    }


def run() -> dict:
    by_kind: dict[str, dict[str, float]] = {}
    totals = {m: 0 for m in METRICS}
    n = 0
    for kind in KINDS:
        agg = {m: 0 for m in METRICS}
        for seed in SEEDS:
            r = score_case(kind, seed)
            for m in METRICS:
                agg[m] += r[m]
        by_kind[kind] = {m: round(agg[m] / len(SEEDS), 3) for m in METRICS}
        for m in METRICS:
            totals[m] += agg[m]
        n += len(SEEDS)
    overall = {m: round(totals[m] / n, 3) for m in METRICS}
    worst = min(overall.values())
    return {"cases": n, "seeds": len(SEEDS), "kinds": KINDS, "metrics": METRICS, "by_kind": by_kind,
            "overall": overall, "floor": FLOOR, "passed": worst >= FLOOR}


def main() -> int:
    r = run()
    print(f"{r['cases']} cases ({len(KINDS)} kinds x {r['seeds']} seeds), floor {r['floor']}")
    print(f"{'kind':<10}" + "".join(f"{m[:12]:>14}" for m in METRICS))
    for k, row in r["by_kind"].items():
        print(f"{k:<10}" + "".join(f"{row[m]:>14.2f}" for m in METRICS))
    print(f"{'overall':<10}" + "".join(f"{r['overall'][m]:>14.2f}" for m in METRICS))
    print("PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
