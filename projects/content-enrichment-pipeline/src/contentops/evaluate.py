"""Offline eval: tagging rules per class, claim detector, summary grounding. Exit 1 if a gate fails."""

from __future__ import annotations

import sys

from . import llm
from .data import CLAIM_EVAL, GROUND_EVAL, TAG_EVAL
from .enrich import rule_tags
from .publish import claim_findings

GATES = {"tag_precision": 1.0, "tag_recall": 0.85, "claims": 1.0, "grounding": 1.0}


def run() -> dict:
    per: dict[str, dict] = {}
    for text, want in TAG_EVAL:
        got = rule_tags(text, limit=1)
        top = got[0] if got else None
        c = per.setdefault(want or "none-expected", {"n": 0, "right": 0})
        c["n"] += 1
        c["right"] += top == want
    tagged = [(text, w) for text, w in TAG_EVAL if w]
    hits = sum(1 for t, w in tagged if (rule_tags(t, 1) or [None])[0] == w)
    wrong = sum(1 for t, w in TAG_EVAL if rule_tags(t, 1) and rule_tags(t, 1)[0] != w)
    answered = sum(1 for t, _ in TAG_EVAL if rule_tags(t, 1))
    precision = (answered - wrong) / answered if answered else 1.0
    recall = hits / len(tagged)
    claims = sum(bool(claim_findings(t)) == flag for t, flag in CLAIM_EVAL) / len(CLAIM_EVAL)
    grounding = sum(llm.grounded(r, s) == ok for r, s, ok in GROUND_EVAL) / len(GROUND_EVAL)
    metrics = {"tag_precision": round(precision, 3), "tag_recall": round(recall, 3),
               "claims": round(claims, 3), "grounding": round(grounding, 3)}
    gate = all(metrics[k] >= v for k, v in GATES.items())
    return {"metrics": metrics, "gates": GATES, "gate": gate, "tag_classes": per,
            "sizes": {"tag": len(TAG_EVAL), "claims": len(CLAIM_EVAL), "grounding": len(GROUND_EVAL)}}


if __name__ == "__main__":
    out = run()
    print(out["metrics"], "PASS" if out["gate"] else "FAIL")
    sys.exit(0 if out["gate"] else 1)
