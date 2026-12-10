"""Score the whole review system (router + agents) per rule, and gate a proposed change against production.

Run: python -m adtrace.evaluate
"""

import copy
import sys

from .data import CASES
from .rules import RULES, check


def _edit(rule_id: str, **changes) -> list[dict]:
    rules = copy.deepcopy(RULES)
    for r in rules:
        if r["id"] == rule_id:
            r.update(changes)
    return rules


CANDIDATES = {
    "health-narrow": {
        "title": "Drop 'prevents' from the disease rule to cut false alarms",
        "rules": lambda: _edit("CPG-HEALTH", when=[r"\b(?:cures?|treats?|heals?)\b"])},
    "apr-v1": {
        "title": "Roll the rate rule back to v1 (APR only)",
        "rules": lambda: _edit("FIN-APR", version=1, requires=[r"\bAPR\b"])},
    "shipping-exempt": {
        "title": "Exempt shipping promises from the no-promises rule (from reviewer dismissals)",
        "rules": lambda: _edit("GEN-GUAR", when=[r"(?<!not )\bguarantee[sd]?\b(?! (?:delivery|shipping)\b)",
                                                r"\brisk[- ]free\b", r"\bwill (?:save|earn|double)\b"])},
}


def score(rules: list[dict], extra: list[dict] | None = None) -> dict:
    cases = [(i, a, w, None, a) for i, a, w in CASES] + [
        (f["industry"], f["ad"], {f["rule"]} if f["verdict"] == "upheld" else set(), {f["rule"]},
         f"{f['sentence']} (your decision)") for f in extra or []]
    counts = {r["id"]: {"tp": 0, "fp": 0, "fn": 0, "misses": [], "false_alarms": []} for r in rules}
    for industry, ad, want, scope, label in cases:
        got = {f["rule"] for f in check(ad, industry, rules)}
        for rid, c in counts.items():
            if scope is not None and rid not in scope:
                continue
            if rid in got and rid in want:
                c["tp"] += 1
            elif rid in got:
                c["fp"] += 1
                c["false_alarms"].append(label)
            elif rid in want:
                c["fn"] += 1
                c["misses"].append(label)
    rows = {}
    for rid, c in counts.items():
        rows[rid] = {**c, "precision": c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0,
                     "recall": c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0}
    return {"cases": len(cases), "feedback_cases": len(extra or []), "rows": rows}


def gate(candidate: str | None, feedback: list[dict] | None = None) -> dict:
    prod = score(RULES, feedback)
    if candidate is None:
        return {"candidate": None, "production": prod, "rows": [], "decision": "baseline"}
    if candidate not in CANDIDATES:
        raise KeyError(candidate)
    new = score(CANDIDATES[candidate]["rules"](), feedback)
    rows = []
    for rid, p in prod["rows"].items():
        n = new["rows"][rid]
        worse = n["recall"] < p["recall"] or n["precision"] < p["precision"]
        better = n["recall"] > p["recall"] or n["precision"] > p["precision"]
        rows.append({"rule": rid, "before": {k: p[k] for k in ("precision", "recall")},
                     "after": {k: n[k] for k in ("precision", "recall")},
                     "status": "worse" if worse else "better" if better else "same",
                     "new_misses": [a for a in n["misses"] if a not in p["misses"]],
                     "fixed": [a for a in p["false_alarms"] if a not in n["false_alarms"]]})
    blocked = [r["rule"] for r in rows if r["status"] == "worse"]
    return {"candidate": candidate, "title": CANDIDATES[candidate]["title"], "production": prod, "rows": rows,
            "decision": "block" if blocked else "ship", "blocked_by": blocked}


if __name__ == "__main__":
    base = score(RULES)
    for rid, r in base["rows"].items():
        print(f"{rid:11} precision={r['precision']:.2f} recall={r['recall']:.2f}")
    failed = False
    for name in CANDIDATES:
        g = gate(name)
        print(f"{name:16} {g['decision']}", ", ".join(g["blocked_by"]))
        failed |= g["decision"] == "block" and name == "shipping-exempt"
    sys.exit(1 if failed else 0)
