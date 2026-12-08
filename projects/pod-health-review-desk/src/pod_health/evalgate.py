"""Release gate for a non-deterministic feature: pooled pass rate with a Wilson interval,
and the spread between runs. Code decides; the model only explains the decision."""
from __future__ import annotations

import math
import re

from pod_health import llm
from pod_health.data import GATE_BASELINE, GATE_CANDIDATES, GATE_CASES, GATE_RUNS

Z = 1.96
MAX_SPREAD = 0.10


def wilson(passes: int, n: int, z: float = Z) -> tuple[float, float]:
    p = passes / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d, (c + m) / d


def summarise(c: dict) -> dict:
    n = GATE_CASES * GATE_RUNS
    k = sum(c["passes"])
    lo, hi = wilson(k, n)
    rates = [p / GATE_CASES for p in c["passes"]]
    return {"name": c["name"], "passes": c["passes"], "rate": round(k / n, 4), "low": round(lo, 4),
            "high": round(hi, 4), "spread": round(max(rates) - min(rates), 4), "n": n}


def decide(base: dict, cand: dict) -> dict:
    if cand["spread"] > MAX_SPREAD:
        d, why = "hold", (f"runs disagree by {cand['spread'] * 100:.1f} points (limit {MAX_SPREAD * 100:.0f}); "
                          "rerun with fixed seeds before trusting the average")
    elif cand["low"] > base["rate"]:
        d, why = "ship", (f"the 95% lower bound {cand['low'] * 100:.1f}% is above the current "
                          f"{base['rate'] * 100:.1f}%")
    else:
        d, why = "keep_current", (f"the 95% lower bound {cand['low'] * 100:.1f}% does not clear the current "
                                  f"{base['rate'] * 100:.1f}%; the gain is not distinguishable from noise")
    return {"decision": d, "why": why}


def table() -> dict:
    base = summarise(GATE_BASELINE)
    rows = [{**summarise(c), **decide(base, summarise(c))} for c in GATE_CANDIDATES]
    return {"baseline": base, "candidates": rows, "runs": GATE_RUNS, "cases": GATE_CASES}


def explain(name: str, visitor: str = "") -> dict:
    t = table()
    row = next((r for r in t["candidates"] if r["name"] == name), None)
    if row is None:
        raise KeyError(name)
    fb = (f"{name}: {row['decision'].replace('_', ' ')}. Average pass rate {row['rate'] * 100:.1f}% against "
          f"{t['baseline']['rate'] * 100:.1f}% today; {row['why']}.")
    out = llm.chat("You explain a model-release decision to a product manager in two plain sentences. "
                   "Use only the numbers given. Say what the risk is if we ship anyway.",
                   f"{name} on {t['cases']} labelled documents, {t['runs']} runs. Decision: {row['decision']}. "
                   f"Average {row['rate'] * 100:.1f}% against {t['baseline']['rate'] * 100:.1f}% today. {row['why']}.",
                   fb, visitor, max_tokens=100)
    allowed = {f"{x * 100:.1f}" for x in (row["rate"], row["low"], t["baseline"]["rate"], row["spread"],
                                          abs(row["rate"] - t["baseline"]["rate"]))}
    bad = [x for x in re.findall(r"\d+\.\d+", out["text"]) if x not in allowed]
    if bad:
        out = {"text": fb, "tier": "offline", "label": f"deterministic template (model stated {bad[0]}, not in the computed numbers)"}
    return {**out, "row": row}
