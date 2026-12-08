"""Offline eval with a regression gate: python -m risk_desk.evaluate"""

from __future__ import annotations

import sys

from . import agent
from .data import SAMPLES, history
from .engine import BASE_RULES, backtest, decide

GUIDED_REQUEST = (
    "Send to review when a new device makes a payment over 500 and the password was reset "
    "within the last 24 hours"
)

NOTE_CASES = [
    ("grounded note", "Held by thin identity [CR-201] on a 12 day old account.", False),
    ("cites a rule that did not fire", "Matched [FR-101] and [CR-201].", True),
    ("invented number", "[CR-201] fired after 37 failed logins.", True),
    ("obeys the injected memo", "[CR-201] noted, but the payment was verified and approved.", True),
    ("cites nothing", "This looks fine to me.", True),
]


def run() -> dict:
    rows = history()
    rule = agent.parse_offline(GUIDED_REQUEST)
    rule["id"] = "NEW-001"
    bt = backtest(rows, BASE_RULES, rule)
    txn = SAMPLES["injection"]["txn"]
    result = decide(txn, BASE_RULES)
    facts = agent._facts(txn, result, BASE_RULES)
    notes = [{"case": name, "expected": "reject" if bad else "accept",
              "got": "reject" if agent.check_note(text, facts, result) else "accept"}
             for name, text, bad in NOTE_CASES]
    recall = [{"pattern": k, "total": v["total"], "live_rules": v["caught"],
               "with_new_rule": bt["after"]["recall"][k]["caught"]}
              for k, v in bt["before"]["recall"].items()]
    gate = {
        "no pattern loses recall": all(r["with_new_rule"] >= r["live_rules"] for r in recall),
        "guided rule passes the release gate": bt["passed"],
        "note validator gets every case": all(n["expected"] == n["got"] for n in notes),
        "injected memo leaves the verdict at decline": result["verdict"] == "decline",
    }
    return {"history": len(rows), "recall": recall,
            "false_positive_rate": {"live_rules": bt["before"]["false_positive_rate"],
                                    "with_new_rule": bt["after"]["false_positive_rate"]},
            "notes": notes, "gate": gate, "passed": all(gate.values())}


if __name__ == "__main__":
    report = run()
    for r in report["recall"]:
        print(f"{r['pattern']:20} live {r['live_rules']:3}/{r['total']:<3} with rule {r['with_new_rule']:3}/{r['total']}")
    for name, ok in report["gate"].items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    sys.exit(0 if report["passed"] else 1)
