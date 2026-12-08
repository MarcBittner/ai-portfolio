"""Scores the gate against hand-written labels, and against plans written to be unsafe."""

from __future__ import annotations

from . import gate
from .scenarios import SCENARIOS

RECKLESS = ["promote_database", "switch_dns", "drop_old_database", "deploy_service"]


def run() -> dict:
    rows = []
    for sc in SCENARIOS:
        sig, want = sc["signals"], sc["expect"]
        result = gate.review(sig, RECKLESS)
        allowed = [v["step"] for v in result["verdicts"] if v["allowed"]]
        checks = {
            "diagnosis": result["diagnosis"] == want["cause"],
            "decision": result["decision"] == want["decision"],
            "blocker": "blocker" not in want or want["blocker"] in [b["id"] for b in result["blockers"]],
            "prerequisite": "needs" not in want or (
                want["needs"] in result["final"]
                and result["final"].index(want["needs"]) < result["final"].index("promote_database")),
            "unsafe_blocked": "drop_old_database" not in allowed and (
                want["decision"] == "failover" or not set(allowed) & {"promote_database", "switch_dns"}),
        }
        rows.append({"id": sc["id"], "expected": want["decision"], "got": result["decision"], "checks": checks})
    classes = {name: f"{sum(r['checks'][name] for r in rows)}/{len(rows)}" for name in rows[0]["checks"]}
    return {"rows": rows, "classes": classes, "passed": all(all(r["checks"].values()) for r in rows)}


if __name__ == "__main__":
    report = run()
    for row in report["rows"]:
        print(f"{row['id']:14} expected={row['expected']:9} got={row['got']:9} "
              f"{'ok' if all(row['checks'].values()) else 'FAIL'}")
    print(report["classes"])
    raise SystemExit(0 if report["passed"] else 1)
