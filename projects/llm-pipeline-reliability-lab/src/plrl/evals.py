"""Evaluation harness: run a (prompt, pipeline config) pair over the labelled set, compare two runs, gate a change."""
from __future__ import annotations

import math
import sys

from . import pipeline as P
from .data import CASES, CATEGORIES, PROMPTS

MIN_ACCURACY = 0.80
MAX_ACCURACY_DROP = 0.03
MAX_CLASS_DROP = 0.34
MIN_VALID = 0.95
MAX_P95_GROWTH = 2.0
MAX_COST_GROWTH = 2.0


def strict_valid(t: dict | None) -> bool:
    return bool(t) and P.check(t, P.Config()) == ""


def p95(xs: list[int]) -> int:
    s = sorted(xs)
    return s[min(len(s) - 1, math.ceil(0.95 * len(s)) - 1)] if s else 0


def run_eval(prompt: str, cfg: P.Config, outage: bool = False) -> dict:
    breaker = P.Breaker()
    rows = []
    for cid, text, cat, pri, email in CASES:
        r = P.run(prompt, text, cid, cfg, breaker, outage)
        t = r.ticket or {}
        rows.append({
            "id": cid, "expected": cat, "got": t.get("category", ""), "ok": r.ok, "valid": strict_valid(r.ticket),
            "cat_ok": t.get("category") == cat, "pri_ok": t.get("priority") == pri, "email_ok": t.get("employee_email") == email,
            "served_by": r.served_by, "attempts": r.attempts, "latency_ms": r.latency_ms, "cost": r.cost, "error": r.error,
        })
    n = len(rows)
    per_class = {}
    for c in CATEGORIES:
        sub = [x for x in rows if x["expected"] == c]
        per_class[c] = round(sum(x["cat_ok"] for x in sub) / len(sub), 3) if sub else None
    return {
        "config": cfg.to_dict(), "outage": outage, "n": n,
        "valid_rate": round(sum(x["valid"] for x in rows) / n, 3),
        "accuracy": round(sum(x["cat_ok"] and x["pri_ok"] and x["email_ok"] and x["valid"] for x in rows) / n, 3),
        "category_acc": round(sum(x["cat_ok"] for x in rows) / n, 3),
        "priority_acc": round(sum(x["pri_ok"] for x in rows) / n, 3),
        "mean_attempts": round(sum(x["attempts"] for x in rows) / n, 2),
        "fallback_share": round(sum(x["served_by"] == "fallback" for x in rows) / n, 3),
        "rejected": sum(1 for x in rows if not x["ok"]),
        "p95_ms": p95([x["latency_ms"] for x in rows]),
        "cost_per_1k": round(sum(x["cost"] for x in rows) / n * 1000, 4),
        "per_class": per_class, "rows": rows,
    }


def compare(base: dict, cand: dict) -> dict:
    b = {r["id"]: r for r in base["rows"]}
    fixed, broken = [], []
    for r in cand["rows"]:
        was = b[r["id"]]["cat_ok"] and b[r["id"]]["valid"]
        now = r["cat_ok"] and r["valid"]
        if now and not was:
            fixed.append(r["id"])
        elif was and not now:
            broken.append(r["id"])
    return {"fixed": fixed, "broken": broken}


def gate(base: dict, cand: dict) -> dict:
    reasons = []
    if cand["accuracy"] < MIN_ACCURACY:
        reasons.append(f"accuracy {cand['accuracy']:.0%} is under the floor of {MIN_ACCURACY:.0%}")
    if base["accuracy"] - cand["accuracy"] > MAX_ACCURACY_DROP:
        reasons.append(f"accuracy fell {base['accuracy'] - cand['accuracy']:.0%} against production (limit {MAX_ACCURACY_DROP:.0%})")
    for c in CATEGORIES:
        b, k = base["per_class"][c], cand["per_class"][c]
        if b is not None and k is not None and b - k > MAX_CLASS_DROP:
            reasons.append(f"'{c}' recall fell from {b:.0%} to {k:.0%}")
    if cand["valid_rate"] < MIN_VALID:
        reasons.append(f"only {cand['valid_rate']:.0%} of outputs were valid tickets (need {MIN_VALID:.0%})")
    if base["p95_ms"] and cand["p95_ms"] > MAX_P95_GROWTH * base["p95_ms"]:
        reasons.append(f"p95 latency grew from {base['p95_ms']} to {cand['p95_ms']} ms")
    if base["cost_per_1k"] and cand["cost_per_1k"] > MAX_COST_GROWTH * base["cost_per_1k"]:
        reasons.append(f"cost per 1k requests grew from {base['cost_per_1k']} to {cand['cost_per_1k']}")
    return {"passed": not reasons, "reasons": reasons, **compare(base, cand)}


def main(argv: list[str] | None = None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if not a or a[0] not in PROMPTS:
        print("usage: plrl-gate <prompt version: " + "|".join(PROMPTS) + "> [config preset]", file=sys.stderr)
        return 2
    preset = a[1] if len(a) > 1 else "resilient"
    base = run_eval(PROMPTS["v1"]["text"], P.PRESETS[preset])
    cand = run_eval(PROMPTS[a[0]]["text"], P.PRESETS[preset])
    g = gate(base, cand)
    print(f"{a[0]} vs v1 on {cand['n']} cases: accuracy {cand['accuracy']:.0%} (v1 {base['accuracy']:.0%}), valid {cand['valid_rate']:.0%}")
    print("PASS" if g["passed"] else "BLOCKED")
    for r in g["reasons"]:
        print(" -", r)
    return 0 if g["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
