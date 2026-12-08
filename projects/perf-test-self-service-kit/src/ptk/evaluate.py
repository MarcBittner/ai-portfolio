"""Offline eval: verdict accuracy per scenario class over generated runs, plus generator lint, with a regression gate."""
from __future__ import annotations

import math
from typing import Any

from . import guidance, scriptgen
from .analyze import analyze
from .data import SCENARIOS, build

SEEDS = range(20)
GATE = 0.9
PROFILES = [
    scriptgen.SAMPLE,
    "The code search service exposes POST /search (100%). Expect 40 rps for 10 minutes, p95 under 450 ms and errors under 1%.",
    "Our pipeline scheduler handles POST /jobs/enqueue (80%) and GET /jobs/:id (20%) at 300 rps for 3 min, p95 under 120 ms, errors under 0.2%.",
]
ASK = [("when should I use constant arrival rate instead of fixed virtual users", "PR-1"),
       ("why does median absolute deviation beat standard deviation for baselines", "PR-3"),
       ("how much headroom should the target load leave below saturation", "PR-5"),
       ("what do I do when my results are noisy", "PR-4"),
       ("who owns the thresholds and evidence", "PR-8")]


def matches(verdict: str, expect: str) -> bool:
    return verdict in ("pass", "inconclusive") if expect == "no-fail" else verdict == expect


def run() -> dict[str, Any]:
    classes, wrong = [], []
    for sc, spec in SCENARIOS.items():
        ok, thr_ok = 0, 0
        for seed in SEEDS:
            res = analyze(build(sc, seed))
            if matches(res["verdict"], spec["expect"]):
                ok += 1
            else:
                wrong.append({"scenario": sc, "seed": seed, "got": res["verdict"], "expected": spec["expect"]})
            thr_ok += matches(res["threshold_only_verdict"], spec["expect"])
        classes.append({"scenario": sc, "expected": spec["expect"], "n": len(SEEDS), "correct": ok,
                        "accuracy": round(ok / len(SEEDS), 3), "threshold_only_accuracy": round(thr_ok / len(SEEDS), 3)})
    gen = []
    for text in PROFILES:
        p = scriptgen.parse(text)
        errs = scriptgen.validate(p, text)
        lint = scriptgen.lint(scriptgen.k6_script(p), p) if not errs else []
        gen.append({"description": text[:60], "errors": errs, "lint_pass": sum(x["ok"] for x in lint), "lint_total": len(lint)})
    ask_ok = sum(bool(h := guidance.search(q, 1)) and h[0]["id"] == want for q, want in ASK)
    total = sum(c["correct"] for c in classes)
    n = sum(c["n"] for c in classes)
    gen_ok = all(not g["errors"] and g["lint_pass"] == g["lint_total"] for g in gen)
    gate = all(c["accuracy"] >= GATE for c in classes) and gen_ok and ask_ok == len(ASK)
    return {"classes": classes, "overall": round(math.fsum([total]) / n, 3), "generator": gen, "ask": {"correct": ask_ok, "n": len(ASK)},
            "gate": {"threshold": GATE, "passed": gate}, "wrong": wrong[:10]}


if __name__ == "__main__":
    r = run()
    for c in r["classes"]:
        print(f"{c['scenario']:18} expect {c['expected']:13} {c['correct']}/{c['n']}  threshold-only {c['threshold_only_accuracy']:.0%}")
    print("generator", r["generator"], "ask", r["ask"], "gate", r["gate"])
    raise SystemExit(0 if r["gate"]["passed"] else 1)
