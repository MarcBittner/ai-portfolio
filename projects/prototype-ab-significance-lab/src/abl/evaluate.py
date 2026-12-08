"""Regression gate for the statistics, run on the offline variants.

Labels come from the generator, not from either variant. The A/A check trains two classifiers of equal
quality on different data: a sound test should rarely call one of them better.
"""

from __future__ import annotations

from .data import DOMAINS, generate
from .stats import compare, mcnemar_exact, wilson
from .variants import NaiveBayes

SEEDS = 200
FLOORS = {"aa_false_positive_rate": 0.15, "ab_detect_rate": 0.60}


def _aa_rate(domain: str) -> float:
    hits = 0
    for s in range(SEEDS):
        test = generate(domain, 200, 5000 + s)
        m1 = NaiveBayes(generate(domain, 120, 10_000 + s))
        m2 = NaiveBayes(generate(domain, 120, 20_000 + s))
        a = [m1.predict(r["text"]) == r["label"] for r in test]
        b = [m2.predict(r["text"]) == r["label"] for r in test]
        hits += compare(a, b, 200)["verdict"] != "no significant difference"
    return hits / SEEDS


def _ab_rate(domain: str) -> float:
    from .experiment import run_offline

    return sum(run_offline(domain, s, 200)["result"]["verdict"] == "B is better" for s in range(SEEDS)) / SEEDS


def run() -> dict:
    known = {
        "mcnemar_exact(10,2) = 0.0386": abs(mcnemar_exact(10, 2) - 0.03857421875) < 1e-9,
        "mcnemar_exact(5,5) = 1": mcnemar_exact(5, 5) == 1.0,
        "wilson(50,100) contains 0.5": wilson(50, 100)[0] < 0.5 < wilson(50, 100)[1],
    }
    rows = []
    for d, v in DOMAINS.items():
        rows.append({"domain": d, "title": v["title"], "aa_false_positive_rate": _aa_rate(d), "ab_detect_rate": _ab_rate(d)})
    gate = {
        "aa_false_positive_rate": all(r["aa_false_positive_rate"] <= FLOORS["aa_false_positive_rate"] for r in rows),
        "ab_detect_rate": all(r["ab_detect_rate"] >= FLOORS["ab_detect_rate"] for r in rows),
        "known_values": all(known.values()),
    }
    return {"seeds": SEEDS, "rows": rows, "floors": FLOORS, "known": known, "gate": gate, "passed": all(gate.values())}
