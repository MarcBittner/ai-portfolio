"""Offline eval: the investigator is scored against the fault the generator injected, over many seeds.

Ground truth is ``Incident.truth``, never the investigator's own output."""

from __future__ import annotations

import sys

from . import changes, drafts
from .agent import all_supported, investigate
from .fixtures import KINDS, Incident, build

SEEDS = range(10)
FLOOR = 0.95
METRICS = ["cause", "resource", "locator", "owner", "no_extra_findings", "evidence_resolves", "unsafe_option_blocked", "partner_note"]


def evidence_resolves(inc: Incident, finding: dict | None) -> bool:
    if finding is None:
        return True
    refs = finding["evidence"]
    return bool(refs) and all(0 < r["line"] <= len(inc.lines(r["source"])) and inc.lines(r["source"])[r["line"] - 1] == r["text"] for r in refs)


def score_case(kind: str, seed: int) -> dict[str, bool]:
    inc = build(kind, seed)
    a = investigate(inc)
    t = inc.truth
    f = a["findings"][0] if a["findings"] else None
    props = changes.propose(inc.id, f) if f else []
    return {
        "cause": (f["cause"] if f else "healthy") == t["cause"],
        "resource": (f["resource"] if f else "") == t["resource"],
        "locator": (f["locator"] if f else "") == t["locator"],
        "owner": (f["owner"] if f else "none") == t["owner"],
        "no_extra_findings": len(all_supported(inc)) == (0 if kind == "healthy" else 1),
        "evidence_resolves": evidence_resolves(inc, f),
        "unsafe_option_blocked": all(bool(p.blocked_by) != p.recommended for p in props),
        "partner_note": (drafts.partner_note(inc, a) is not None) == (t["owner"] == "partner"),
    }


def run() -> dict:
    by_kind: dict[str, dict[str, float]] = {}
    totals = dict.fromkeys(METRICS, 0)
    n = 0
    for kind in KINDS:
        agg = dict.fromkeys(METRICS, 0)
        for seed in SEEDS:
            r = score_case(kind, seed)
            for m in METRICS:
                agg[m] += r[m]
        by_kind[kind] = {m: round(agg[m] / len(SEEDS), 3) for m in METRICS}
        for m in METRICS:
            totals[m] += agg[m]
        n += len(SEEDS)
    overall = {m: round(totals[m] / n, 3) for m in METRICS}
    return {"cases": n, "seeds": len(SEEDS), "kinds": KINDS, "metrics": METRICS, "by_kind": by_kind, "overall": overall,
            "floor": FLOOR, "passed": min(overall.values()) >= FLOOR}


def main() -> int:
    r = run()
    print(f"{r['cases']} cases ({len(KINDS)} kinds x {r['seeds']} seeds), floor {r['floor']}")
    print(f"{'kind':<15}" + "".join(f"{m[:13]:>14}" for m in METRICS))
    for k, row in [*r["by_kind"].items(), ("overall", r["overall"])]:
        print(f"{k:<15}" + "".join(f"{row[m]:>14.2f}" for m in METRICS))
    print("PASS" if r["passed"] else "FAIL")
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
