"""Per-rule precision and recall against the hand labels, plus notice and letter checks."""
from __future__ import annotations

import sys
from datetime import date

from demurrage_audit import ai, feeds, rules, truth


def _cases():
    sample = {r["line"]: r for r in rules.audit(feeds.ingest()["events"])["lines"]}
    for lid, want in truth.SAMPLE.items():
        yield lid, sample[lid], want
    for name, line, rows, issued, want in truth.EDGE:
        events = feeds.ingest(rows, [])["events"]
        yield name, rules.audit_line(line, events, issued=date.fromisoformat(issued)), want


def evaluate() -> dict:
    per = {r: {"rule": r, "expected": 0, "found": 0, "correct": 0} for r in rules.RULES}
    failures, n = [], 0
    for name, got, (verdict, want_rules, allowed) in _cases():
        n += 1
        got_rules = {f["rule"] for f in got["findings"]}
        for r in want_rules:
            per[r]["expected"] += 1
            per[r]["correct"] += r in got_rules
        for r in got_rules:
            per[r]["found"] += 1
        if (got["verdict"], got_rules, got["allowed"]) != (verdict, want_rules, allowed):
            failures.append(f"{name}: got {got['verdict']} {sorted(got_rules)} ${got['allowed']}")
    notices_ok = 0
    for text, want in truth.NOTICES:
        p = ai.rule_read(text)
        got = (p["from"], p["to"]) if p else None
        notices_ok += got == want
        if got != want:
            failures.append(f"notice '{text}': got {got}")
    result = rules.audit(feeds.ingest()["events"])
    for k, v in truth.SAMPLE_TOTALS.items():
        if result["totals"][k] != v:
            failures.append(f"total {k}: got {result['totals'][k]} want {v}")
    bad_letter_refused = not ai.check_letter("We dispute $9,999 of this invoice.", result)[0]
    if not bad_letter_refused:
        failures.append("a letter with an invented amount was accepted")
    return {"cases": n, "per_rule": [p for p in per.values() if p["expected"] or p["found"]],
            "notices": f"{notices_ok}/{len(truth.NOTICES)}", "invented_amount_refused": bad_letter_refused,
            "failures": failures, "passed": not failures}


if __name__ == "__main__":
    out = evaluate()
    print(f"{'rule':<16}{'expected':>9}{'found':>7}{'correct':>9}")
    for p in out["per_rule"]:
        print(f"{p['rule']:<16}{p['expected']:>9}{p['found']:>7}{p['correct']:>9}")
    print(f"cases {out['cases']}, notices {out['notices']}, gate {'PASS' if out['passed'] else 'FAIL'}")
    for f in out["failures"]:
        print("  " + f)
    sys.exit(0 if out["passed"] else 1)
