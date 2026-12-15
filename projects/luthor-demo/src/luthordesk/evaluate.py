"""Score the checks on labelled claims, per rule. A rule that drops below its baseline fails the gate.

Run: python -m luthordesk.evaluate
"""

import sys

from .rules import RULES, check_claim

_PP = " Past performance does not guarantee future results."

CASES: list[tuple[str, str, set[str]]] = [
    ("Your income is guaranteed.", "", {"GUARANTEE"}),
    ("A risk-free way to save.", "", {"GUARANTEE"}),
    ("The fund will outperform the index.", "", {"GUARANTEE"}),
    ("You cannot lose with this strategy.", "", {"GUARANTEE"}),
    ("Returns are not guaranteed.", "", set()),
    ("We are the best manager in the region.", "", {"SUPERLATIVE"}),
    ("A leading choice for retirees.", "", {"SUPERLATIVE"}),
    ("No other manager comes close.", "", {"SUPERLATIVE"}),
    ("We act in your best interest.", "", set()),
    ("Our analysts watch leading indicators.", "", set()),
    ("The fund returned 12.0% gross since inception.", _PP, {"NET"}),
    ("The fund returned 12.0% gross and 10.9% net since inception.", _PP, set()),
    ("The fund returned 8.0% net last year.", _PP, {"PERIODS"}),
    ("The fund returned 8.0% net since inception.", "", {"PASTPERF"}),
    ("In back-tested results the model beat cash.", "", {"HYPOTHETICAL"}),
    ("An investor would have earned double.", "", {"HYPOTHETICAL"}),
    ('"Great service," says one client.', "", {"TESTIMONIAL"}),
    ('"Great service," says one client, who was not paid.', "", set()),
    ("A safe home for your savings.", "", {"SAFETY"}),
    ("A low-risk fund, though you can lose money.", "", set()),
    ("Our office is open on weekdays.", "", set()),
    ("The expense ratio is 0.45% a year.", "", set()),
]

# Two paraphrases the patterns do not catch are kept as cases, so recall on those rules is below 1.
BASELINE = {"GUARANTEE": (1.0, 0.75), "SUPERLATIVE": (1.0, 0.66), "NET": (1.0, 1.0), "PERIODS": (1.0, 1.0),
            "PASTPERF": (1.0, 1.0), "HYPOTHETICAL": (1.0, 1.0), "TESTIMONIAL": (1.0, 1.0), "SAFETY": (1.0, 1.0)}


def evaluate() -> dict:
    results = [(claim, {f["rule"] for f in check_claim(claim, claim + extra)}, labels)
               for claim, extra, labels in CASES]
    rows = []
    for rule, meta in RULES.items():
        tp = sum(rule in got and rule in want for _, got, want in results)
        fp = sum(rule in got and rule not in want for _, got, want in results)
        misses = [c for c, got, want in results if rule in want and rule not in got]
        precision = tp / (tp + fp) if tp + fp else 1.0
        recall = tp / (tp + len(misses)) if tp + len(misses) else 1.0
        low_p, low_r = BASELINE[rule]
        rows.append({"rule": rule, "section": meta["section"], "title": meta["title"], "cases": tp + len(misses),
                     "precision": precision, "recall": recall, "misses": misses,
                     "passed": precision >= low_p and recall >= low_r})
    return {"cases": len(CASES), "rows": rows, "passed": all(r["passed"] for r in rows)}


if __name__ == "__main__":
    out = evaluate()
    for r in out["rows"]:
        print(f"{r['section']} {r['title']:34} n={r['cases']} precision={r['precision']:.2f} "
              f"recall={r['recall']:.2f} {'pass' if r['passed'] else 'FAIL'}")
    print("gate:", "pass" if out["passed"] else "FAIL")
    sys.exit(0 if out["passed"] else 1)
