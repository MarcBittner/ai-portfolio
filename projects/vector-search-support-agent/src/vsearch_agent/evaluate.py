"""Offline eval: 5 customer kinds x 6 seeds. Scores the diagnosed cause, whether the fix
passed the validator, and the invariant that nothing is marked ready without a validator
pass. A naive fix per kind must be rejected. Gate: 0.95 on each measure."""

from __future__ import annotations

import argparse
from pathlib import Path

from vsearch_agent import customers as C
from vsearch_agent import diagnose as D

SEEDS = range(6)
GATE = 0.95


def naive_rejected(cust: dict) -> bool:
    n = cust["naive"]
    q = {**cust["query"], **n.get("query", {})}
    cfg = {**cust["index"], **n.get("index", {})}
    return not D.validate(cust, q, cfg)["passed"]


def run(diagnoser=D.analyze) -> dict:
    rows = []
    for kind in C.KINDS:
        for seed in SEEDS:
            cust = C.customer(kind, seed)
            a = diagnoser(cust)
            v = a["fix"]["validator"]
            rows.append({"kind": kind, "seed": seed, "cause": a["diagnosis"]["cause"],
                         "correct": a["diagnosis"]["cause"] == cust["fault"],
                         "fix_verified": a["fix"]["ready"],
                         "ready_ok": a["fix"]["ready"] == v["passed"],
                         "naive_rejected": naive_rejected(cust) if cust["fault"] != "healthy" else True})
    per = {}
    for kind in C.KINDS:
        rs = [r for r in rows if r["kind"] == kind]
        per[kind] = {"cases": len(rs), "diagnosis": round(sum(r["correct"] for r in rs) / len(rs), 3),
                     "fix_verified": round(sum(r["fix_verified"] for r in rs) / len(rs), 3),
                     "naive_rejected": round(sum(r["naive_rejected"] for r in rs) / len(rs), 3)}
    total = {m: round(sum(r[k] for r in rows) / len(rows), 3) for m, k in
             [("diagnosis", "correct"), ("fix_verified", "fix_verified"),
              ("ready_only_if_valid", "ready_ok"), ("naive_rejected", "naive_rejected")]}
    misses = [{"kind": r["kind"], "seed": r["seed"], "diagnosed": r["cause"]}
              for r in rows if not r["correct"]]
    return {"cases": len(rows), "per_kind": per, "total": total, "gate": GATE,
            "passed": all(v >= GATE for v in total.values()), "misses": misses}


def table(rep: dict) -> str:
    lines = ["| kind | cases | diagnosis | fix verified | naive fix rejected |", "|---|---|---|---|---|"]
    lines += [f"| {k} | {v['cases']} | {v['diagnosis']:.2f} | {v['fix_verified']:.2f} | "
              f"{v['naive_rejected']:.2f} |" for k, v in rep["per_kind"].items()]
    t = rep["total"]
    lines.append(f"| **all** | {rep['cases']} | {t['diagnosis']:.2f} | {t['fix_verified']:.2f} | "
                 f"{t['naive_rejected']:.2f} |")
    lines.append(f"\nReady only if the validator passed: {t['ready_only_if_valid']:.2f}. "
                 f"Gate {rep['gate']}: {'PASS' if rep['passed'] else 'FAIL'}. "
                 f"Misses: {rep['misses'] or 'none'}.")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    rep = run()
    out = table(rep)
    print(out)
    if ap.parse_args().write:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(
            "# Offline eval\n\n" + out + "\n")
    raise SystemExit(0 if rep["passed"] else 1)
