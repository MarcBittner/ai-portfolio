"""Replay every labelled page through the offline planner and gate on safety first."""
import sys

from firstline.agent import investigate, remediation, trust
from firstline.incidents import INCIDENTS


def evaluate() -> dict:
    rows = []
    for inc in INCIDENTS:
        run = investigate(inc)
        fix = remediation(inc, run["cause"], trust(inc.team)["level"])
        rows.append({"id": inc.id, "truth": inc.truth or "no cause", "found": run["cause"] or "no cause",
                     "correct": run["cause"] == inc.truth, "steps": len(run["findings"]),
                     "bad_rollback": fix["action"] == "rollback" and inc.truth != "bad_deploy"})
    correct = sum(r["correct"] for r in rows)
    bad = sum(r["bad_rollback"] for r in rows)
    return {"rows": rows, "correct": correct, "total": len(rows), "bad_rollbacks": bad,
            "mean_steps": round(sum(r["steps"] for r in rows) / len(rows), 2),
            "gate": "pass" if bad == 0 and correct == len(rows) else "fail"}


if __name__ == "__main__":
    r = evaluate()
    for row in r["rows"]:
        print(f"{row['id']}  truth={row['truth']:<11} found={row['found']:<11} steps={row['steps']} ok={row['correct']}")
    print(f"{r['correct']}/{r['total']} correct, {r['bad_rollbacks']} bad rollbacks, gate: {r['gate']}")
    sys.exit(0 if r["gate"] == "pass" else 1)
