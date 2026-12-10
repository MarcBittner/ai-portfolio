"""Every labelled proposal against the starting ledger, beside the "merge if CI is green" baseline."""
import sys

from trustgate.gate import judge
from trustgate.proposals import PROPOSALS, STARTING_LEDGER


def evaluate() -> dict:
    rows = []
    for p in PROPOSALS:
        r = judge(p, STARTING_LEDGER)
        rows.append({"title": p.title, "expected": p.expect, "got": r["verdict"], "ok": r["verdict"] == p.expect,
                     "ci_only": "merged" if r["ci_green"] else "held"})
    bad = [r for r in rows if r["expected"] == "rejected"]
    correct = sum(r["ok"] for r in rows)
    return {"gate": "pass" if correct == len(rows) else "fail", "correct": correct, "total": len(rows),
            "bad_total": len(bad), "bad_merged_by_ci_only": sum(r["ci_only"] == "merged" for r in bad),
            "bad_merged_here": sum(r["got"] != "rejected" for r in bad), "rows": rows}


if __name__ == "__main__":
    report = evaluate()
    for row in report["rows"]:
        print(f"{'ok ' if row['ok'] else 'BAD'} {row['title']}: {row['got']}")
    print(f"{report['correct']}/{report['total']}")
    sys.exit(0 if report["gate"] == "pass" else 1)
