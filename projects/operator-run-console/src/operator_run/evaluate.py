"""Offline eval: 12 labelled disputes, per-class verdict accuracy, policy-citation recall."""

from __future__ import annotations

import math
from collections import defaultdict

from .data import CASES
from .decide import decide
from .operator import INDEX, retrieval_query


def expected_verdict(expect: str) -> str:
    return "refund" if expect == "refund_needs_approval" else expect


def report() -> dict:
    classes: dict[str, list[bool]] = defaultdict(list)
    cites_ok: list[bool] = []
    approval_ok: list[bool] = []
    retrieved_ok: list[bool] = []
    rows = []
    for c in CASES:
        v = decide(c)
        want = expected_verdict(c["expect"])
        ok = v["verdict"] == want
        classes[c["reason"]].append(ok)
        cites_ok.append(set(c["cites"]) <= set(v["cites"]))
        top = {h["id"] for h in INDEX.search(retrieval_query(c), k=3)}
        retrieved_ok.append(set(v["cites"]) <= top)
        approval_ok.append(v["needs_approval"] == (
            c["expect"] in ("refund_needs_approval", "block_and_review")))
        rows.append({"id": c["id"], "reason": c["reason"], "expected": want, "got": v["verdict"],
                     "ok": ok})
    per_class = {k: {"n": len(v), "accuracy": math.fsum(v) / len(v)}
                 for k, v in sorted(classes.items())}
    n = len(CASES)
    return {"n": n, "per_class": per_class,
            "citation_recall": math.fsum(cites_ok) / n,
            "retrieval_recall": math.fsum(retrieved_ok) / n,
            "approval_gate_accuracy": math.fsum(approval_ok) / n,
            "verdict_accuracy": math.fsum(r["ok"] for r in rows) / n, "rows": rows}


if __name__ == "__main__":
    r = report()
    for k, v in r["per_class"].items():
        print(f"{k:24s} n={v['n']} acc={v['accuracy']:.2f}")
    print(f"verdict {r['verdict_accuracy']:.2f} cites {r['citation_recall']:.2f} "
          f"retrieval {r['retrieval_recall']:.2f} gate {r['approval_gate_accuracy']:.2f}")
    raise SystemExit(0 if r["verdict_accuracy"] == 1.0 else 1)
