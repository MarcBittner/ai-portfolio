"""Offline eval: every scenario at several seeds, scored against the catalog's own ground truth."""

from __future__ import annotations

import sys

from pitrdesk import catalog, planner, policy

SEEDS = range(8)


def run() -> dict:
    rows = []
    for sid, sc in catalog.SCENARIOS.items():
        ok_verdict = ok_until = ok_backup = ok_policy = 0
        for seed in SEEDS:
            cat = catalog.build(sid, seed)
            p = planner.plan(cat, sc.rto_min)
            t = cat.truth
            ok_verdict += p["verdict"] == t["verdict"]
            ok_until += p["until"] == t["until"]
            ok_backup += p["backup"] == t["backup"]
            prop = policy.rules_proposal(cat.db_gb, sc.rpo_s, sc.rto_min)
            ev = policy.evaluate(cat.db_gb, prop, sc.rpo_s, sc.rto_min) if prop else {}
            ok_policy += bool(ev) and ev["rpo_ok"] and ev["rto_ok"]
        n = len(SEEDS)
        rows.append({"scenario": sid, "title": sc.title, "n": n, "verdict": ok_verdict / n,
                     "recoverable_until": ok_until / n, "backup": ok_backup / n,
                     "policy_fix": ok_policy / n})
    gate = all(r[k] == 1.0 for r in rows for k in ("verdict", "recoverable_until", "backup",
                                                   "policy_fix"))
    return {"rows": rows, "gate": "pass" if gate else "fail", "seeds": len(SEEDS)}


def main() -> int:
    res = run()
    print(f"{'scenario':18} {'verdict':>8} {'until':>8} {'backup':>8} {'policy':>8}")
    for r in res["rows"]:
        print(f"{r['scenario']:18} {r['verdict']:8.2f} {r['recoverable_until']:8.2f} "
              f"{r['backup']:8.2f} {r['policy_fix']:8.2f}")
    print("gate:", res["gate"])
    return 0 if res["gate"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
