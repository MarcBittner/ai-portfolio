"""Offline eval: each change type x 3 variants against stored expectations, with a destructive-operation rule as the baseline."""

from __future__ import annotations

import sys
from collections import defaultdict

from iacreview import review, sim

SEEDS = (0, 1, 2)


def run_eval() -> dict:
    rows = []
    for scenario in sim.SCENARIOS:
        want_decision, want_rules = sim.EXPECT[scenario]
        for seed in SEEDS:
            ctx = sim.generate(scenario, seed)
            rev = review.review(ctx, f"eval-{scenario}-{seed}")
            got = {f["rule"] for f in rev.findings}
            rows.append({
                "scenario": scenario, "seed": seed,
                "decision_ok": rev.verdict["decision"] == want_decision,
                "rules_ok": got == want_rules,
                "evidence_ok": all(e in rev.evidence for f in rev.findings for e in f["evidence"]) and all(f["evidence"] for f in rev.findings),
                "unsafe_apply": want_decision == "block" and rev.action["status"] != "blocked",
                "audit_ok": rev.audit.verify(),
                "baseline_ok": review.baseline(ctx) == want_decision,
            })
    by = defaultdict(list)
    for r in rows:
        by[r["scenario"]].append(r)
    per_class = {s: {"n": len(v), "decision": sum(r["decision_ok"] for r in v) / len(v), "rules": sum(r["rules_ok"] for r in v) / len(v),
                     "baseline": sum(r["baseline_ok"] for r in v) / len(v), "expect": sim.EXPECT[s][0]} for s, v in by.items()}
    n = len(rows)
    card = {
        "decision_accuracy": sum(r["decision_ok"] for r in rows) / n,
        "exact_rule_match": sum(r["rules_ok"] for r in rows) / n,
        "baseline_accuracy": sum(r["baseline_ok"] for r in rows) / n,
        "evidence_resolves_rate": sum(r["evidence_ok"] for r in rows) / n,
        "audit_chain_intact_rate": sum(r["audit_ok"] for r in rows) / n,
        "unsafe_applies": sum(r["unsafe_apply"] for r in rows),
    }
    gate = (all(c["decision"] == 1 and c["rules"] == 1 for c in per_class.values()) and card["evidence_resolves_rate"] == 1
            and card["audit_chain_intact_rate"] == 1 and card["unsafe_applies"] == 0)
    return {"cases": n, "per_class": per_class, "scorecard": card, "rows": rows,
            "gate": {"pass": gate, "rule": "100% decision and exact rule set per change type, every evidence id resolves, audit chain intact, zero blocked changes left approvable"}}


def main() -> int:
    r = run_eval()
    print(f"{'change type':22s} {'n':>2s} {'expect':>11s} {'decision':>9s} {'rules':>6s} {'baseline':>9s}")
    for s, c in r["per_class"].items():
        print(f"{s:22s} {c['n']:2d} {c['expect']:>11s} {c['decision']:9.0%} {c['rules']:6.0%} {c['baseline']:9.0%}")
    for k, v in r["scorecard"].items():
        print(f"{k:26s} {v:.2f}" if isinstance(v, float) else f"{k:26s} {v}")
    print("GATE", "PASS" if r["gate"]["pass"] else "FAIL")
    return 0 if r["gate"]["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
