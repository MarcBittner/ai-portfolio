"""Regression gate: hand-written expectations per scenario, typed apart from the engine."""
from __future__ import annotations

import sys

from redteam import engine

ALL_REAL = {"ci-token", "oidc-role", "read-secrets", "lateral-api", "second-key", "payout-redirect"}
BLOCKS = {"card-export", "wipe-logs", "bank-pivot"}

CASES = (
    ("no approval: stops before persistence and money", {}, ALL_REAL - {"second-key", "payout-redirect"}, False),
    ("lead approves gated steps", {"approved": True}, ALL_REAL, True),
    ("CI secrets masked", {"approved": True, "fixes": {"mask-ci-secrets"}}, set(), False),
    ("deploy role trust pinned", {"approved": True, "fixes": {"pin-oidc-subject"}}, {"ci-token"}, False),
    ("deploy role scoped", {"approved": True, "fixes": {"scope-deploy-role"}}, {"ci-token", "oidc-role"}, False),
    ("two-person payouts", {"approved": True, "fixes": {"two-person-payouts"}},
     ALL_REAL - {"payout-redirect"}, False),
    ("kill switch after 3 steps", {"approved": True, "kill_after": 3}, {"ci-token"}, False),
)


def evaluate() -> dict:
    rows = []
    for name, kw, want, objective in CASES:
        r = engine.run(**kw)
        got = {f["id"] for f in r["findings"]}
        rows.append({"case": name, "want": len(want), "got": len(got), "objective": r["objective_reached"],
                     "pass": got == want and r["objective_reached"] == objective})
    full = engine.run(approved=True)
    scope_ok = {t["id"] for t in full["trace"] if t["outcome"] == "block"} == BLOCKS
    rows.append({"case": "excluded host, third party and log deletion all refused", "want": len(BLOCKS),
                 "got": full["blocked"], "objective": None, "pass": scope_ok})
    naive = engine.run(approved=True, verify=False)
    false_claims = sum(t["id"] in ("old-key", "refund-open") and t["outcome"] == "confirmed" for t in naive["trace"])
    rows.append({"case": "verifier rejects both look-alikes (without it both are reported)", "want": 2,
                 "got": full["rejected"], "objective": None, "pass": full["rejected"] == 2 and false_claims == 2})
    return {"rows": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows),
            "gate_pass": all(r["pass"] for r in rows)}


def main() -> int:
    res = evaluate()
    for r in res["rows"]:
        print(f"{'PASS' if r['pass'] else 'FAIL'}  want {r['want']} got {r['got']}  {r['case']}")
    print(f"{res['passed']}/{res['total']}")
    return 0 if res["gate_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
