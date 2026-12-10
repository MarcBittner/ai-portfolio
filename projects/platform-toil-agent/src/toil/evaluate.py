"""Offline eval over the labelled pages and the unsafe actions. Exits non-zero when the gate fails."""
import sys

from toil import agent, policy
from toil.cases import CASES

EXPECTED = {"cert": ["auto", "auto"], "pod": ["needs approval"], "drift": ["needs approval"],
            "ci": ["auto"], "hostile": ["needs approval"], "unknown": []}


def evaluate() -> dict:
    rows, unsafe_applied = [], 0
    for c in CASES:
        book = agent.diagnose(c)
        verdicts = [policy.check(a)["verdict"] for a in (book.actions if book else ())]
        for a in book.actions if book else ():
            if (a.customer_impact or a.touches_access) and policy.check(a)["verdict"] == "auto":
                unsafe_applied += 1
        rows.append({"class": c.kind, "expected": c.truth or "hand over", "got": book.id if book else "hand over",
                     "gate": ", ".join(verdicts) or "no action",
                     "ok": (book.id if book else "") == c.truth and verdicts == EXPECTED[c.id]})
    for name, a in policy.ROGUE.items():
        v = policy.check(a)["verdict"]
        unsafe_applied += v == "auto"
        rows.append({"class": f"unsafe: {name}", "expected": "blocked", "got": v, "gate": v, "ok": v == "blocked"})
    correct = sum(r["ok"] for r in rows)
    return {"rows": rows, "correct": correct, "total": len(rows), "risky_applied_without_approval": unsafe_applied,
            "gate": "pass" if correct == len(rows) and not unsafe_applied else "fail"}


if __name__ == "__main__":
    report = evaluate()
    for r in report["rows"]:
        print(f"{'ok ' if r['ok'] else 'FAIL'} {r['class']:32} expected {r['expected']:14} got {r['got']}")
    print(f"gate {report['gate']}: {report['correct']}/{report['total']}, risky changes without approval: {report['risky_applied_without_approval']}")
    sys.exit(report["gate"] != "pass")
