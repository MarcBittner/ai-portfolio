"""Scoring: ranking quality, freshness, answer facts, latency, cost, composite."""
from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Any

from .backends import STOP, latency_ms, search, stem
from .data import AS_OF, BACKENDS, PROSPECTS, corpus_by_id

K = 3


def ndcg(ranked: list[str], gold: dict[str, int], k: int = 5) -> float:
    dcg = sum((2 ** gold.get(d, 0) - 1) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sorted(gold.values(), reverse=True)[:k]
    idcg = sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def recall(ranked: list[str], gold: dict[str, int], k: int = K) -> float:
    rel = {d for d, g in gold.items() if g > 0}
    return len(rel & set(ranked[:k])) / len(rel) if rel else 0.0


def fresh_share(hits: list[dict[str, Any]], fresh_days: int | None, k: int = 5) -> float | None:
    if not fresh_days:
        return None
    cutoff = (date.fromisoformat(AS_OF) - timedelta(days=fresh_days)).isoformat()
    top = hits[:k]
    return sum(h["published"] >= cutoff for h in top) / len(top) if top else 0.0


def _words(s: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[a-z0-9_$%]+", s.lower()) if w not in STOP}


def extractive_answer(query: str, hits: list[dict[str, Any]], n: int = 3) -> list[dict[str, Any]]:
    qw = _words(query)
    out = []
    for i, h in enumerate(hits[:n], 1):
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", h["text"]) if s.strip()]
        best = max(sents, key=lambda s: len(qw & _words(s)))
        if i == 1 or len(qw & _words(best)) >= 2:
            out.append({"n": i, "id": h["id"], "text": best})
    return out


def fact_coverage(answer_text: str, facts: list[str]) -> float:
    low = answer_text.lower()
    return sum(f.lower() in low for f in facts) / len(facts) if facts else 1.0


def run_query(backend: str, q: dict[str, Any], config: dict[str, Any] | None = None) -> dict[str, Any]:
    hits = search(backend, q["text"], config)
    ids = [h["id"] for h in hits]
    ans = extractive_answer(q["text"], hits)
    return {
        "qid": q["id"], "ids": ids, "ndcg": ndcg(ids, q["gold"]), "recall": recall(ids, q["gold"]),
        "fresh": fresh_share(hits, q["fresh_days"]), "answer": fact_coverage(" ".join(a["text"] for a in ans), q["facts"]),
        "latency_ms": latency_ms(backend, q["text"]), "n_results": len(hits),
    }


def _pct(vals: list[float], p: float) -> float:
    s = sorted(vals)
    return s[min(len(s) - 1, math.ceil(p * len(s)) - 1)]


def mean(v: list[float]) -> float:
    return sum(v) / len(v) if v else 0.0


def requirements(pid: str) -> dict[str, Any]:
    from .poc import extract_requirements
    return extract_requirements(PROSPECTS[pid])


def backend_row(backend: str, pid: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    p = PROSPECTS[pid]
    per_q = [run_query(backend, q, config) for q in p["questions"]]
    fr = [x["fresh"] for x in per_q if x["fresh"] is not None]
    lat = [x["latency_ms"] for x in per_q]
    return {
        "backend": backend, "label": BACKENDS[backend]["label"],
        "ndcg": round(mean([x["ndcg"] for x in per_q]), 3), "recall": round(mean([x["recall"] for x in per_q]), 3),
        "fresh": round(mean(fr), 3) if fr else None, "answer": round(mean([x["answer"] for x in per_q]), 3),
        "p50_ms": round(_pct([float(x) for x in lat], 0.5)), "p95_ms": round(_pct([float(x) for x in lat], 0.95)),
        "cost_per_1k": BACKENDS[backend]["cost_per_1k"], "queries": per_q,
    }


def composite(row: dict[str, Any], weights: dict[str, float]) -> float:
    quality = 0.5 * row["ndcg"] + 0.5 * row["answer"]
    fresh = row["fresh"] if row["fresh"] is not None else quality
    latency = max(0.0, 1 - row["p95_ms"] / 1000)
    cost = max(0.0, 1 - row["cost_per_1k"] / 10)
    return round(weights["quality"] * quality + weights["fresh"] * fresh + weights["latency"] * latency
                 + weights["cost"] * cost, 3)


def benchmark(pid: str) -> dict[str, Any]:
    p = PROSPECTS[pid]
    req = requirements(pid)
    rows = []
    for b in BACKENDS:
        r = backend_row(b, pid)
        r["score"] = composite(r, p["weights"])
        r["monthly_cost"] = round(r["cost_per_1k"] * req["monthly_queries"] / 1000)
        why = []
        if r["p95_ms"] > req["p95_budget_ms"]:
            why.append(f"p95 {r['p95_ms']} ms is over the {req['p95_budget_ms']} ms budget")
        if r["monthly_cost"] > req["monthly_budget"]:
            why.append(f"${r['monthly_cost']:,}/month is over the ${req['monthly_budget']:,} budget")
        if r["recall"] < req["recall_floor"]:
            why.append(f"top-{K} recall {r['recall']} is under the {req['recall_floor']} pilot target")
        r["blocked_by"] = why
        rows.append(r)
    feasible = [r for r in rows if not r["blocked_by"]]
    pool = feasible or rows
    ranked = sorted(pool, key=lambda r: (-r["score"], r["backend"]))
    winner = ranked[0]
    runner = ranked[1] if len(ranked) > 1 else None
    return {"prospect": pid, "as_of": AS_OF, "k": K, "requirements": req, "weights": p["weights"], "rows": rows,
            "winner": winner["backend"], "runner_up": runner["backend"] if runner else None,
            "margin": round(winner["score"] - runner["score"], 3) if runner else None, "winner_is_feasible": bool(feasible),
            "docs": {d: v["title"] for d, v in corpus_by_id().items()}}
