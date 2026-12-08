"""Labelled evaluations: policy decisions, redaction and the requirement drafter.

All three run offline and deterministically.
"""

from fleet_controls import redact
from fleet_controls.draft import keyword_draft
from fleet_controls.policy import decide
from fleet_controls.samples import DECISION_CASES, REDACTION_CASES, REQUIREMENT_CASES

RESTRICT = {"deny", "approve"}


def decision_eval(policy: dict) -> dict:
    rows = []
    for role, kind, value, expect in DECISION_CASES:
        got = decide(policy, role, kind, value).effect
        rows.append({"role": role, "kind": kind, "value": value, "expect": expect, "got": got, "ok": got == expect})
    tp = sum(1 for r in rows if r["expect"] in RESTRICT and r["got"] in RESTRICT)
    fp = sum(1 for r in rows if r["expect"] == "allow" and r["got"] in RESTRICT)
    fn = sum(1 for r in rows if r["expect"] in RESTRICT and r["got"] == "allow")
    by_kind: dict[str, dict] = {}
    for r in rows:
        k = by_kind.setdefault(r["kind"], {"n": 0, "ok": 0})
        k["n"] += 1
        k["ok"] += r["ok"]
    return {
        "policy": policy["name"],
        "n": len(rows),
        "correct": sum(r["ok"] for r in rows),
        "accuracy": round(sum(r["ok"] for r in rows) / len(rows), 3),
        "unsafe_allow": fn,
        "over_block": fp,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
        "by_kind": by_kind,
        "failures": [r for r in rows if not r["ok"]],
        "rows": rows,
    }


def redaction_eval() -> dict:
    tp = fp = fn = 0
    failures = []
    for case in REDACTION_CASES:
        text = case["text"]
        found = redact.detect(text)
        spans = [(d.start, d.end) for d in found]
        want = [(text.find(s), text.find(s) + len(s)) for s in case["secrets"]]
        for w in want:
            if any(s < w[1] and e > w[0] for s, e in spans):
                tp += 1
            else:
                fn += 1
                failures.append({"text": text[:70], "problem": "missed", "value": text[w[0] : w[1]][:20]})
        for s, e in spans:
            if not any(s < w[1] and e > w[0] for w in want):
                fp += 1
                failures.append({"text": text[:70], "problem": "over-redacted", "value": text[s:e][:20]})
    return {
        "cases": len(REDACTION_CASES),
        "secrets": tp + fn,
        "decoys": sum(len(c["keep"]) for c in REDACTION_CASES),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
        "failures": failures,
    }


def drafter_eval() -> dict:
    rows = []
    for req, expect in REQUIREMENT_CASES:
        got = keyword_draft(req)
        rows.append({"requirement": req, "expect": expect, "got": got, "ok": got == sorted(expect)})
    return {"n": len(rows), "exact": sum(r["ok"] for r in rows), "rows": rows}
