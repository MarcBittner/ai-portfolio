"""Measure a ranking change and decide SHIP or BLOCK. No model takes part in the verdict."""

from __future__ import annotations

import math
from functools import lru_cache

from searchgate import data
from searchgate.rank import KNOBS, Config, Index, apply

THRESHOLDS = {"max_class_ndcg_drop": 0.02, "max_class_mrr_drop": 0.02, "monthly_budget_usd": 1500}

# illustrative capacity model, not a vendor price list
SCALE = {"documents": 20_000_000, "replicas": 3, "usd_per_gb_month": 7.0, "base_usd": 600.0}

PRODUCTS = data.catalog()
QUERIES = data.queries(PRODUCTS)
BASE = Config()


@lru_cache(maxsize=48)
def index(cfg: Config) -> Index:
    return Index(PRODUCTS, cfg)


def ndcg(ranked: list[str], rels: dict[str, int], k: int = 10) -> float:
    def dcg(gains: list[int]) -> float:
        return math.fsum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(gains))

    ideal = dcg(sorted(rels.values(), reverse=True)[:k])
    return dcg([rels.get(d, 0) for d in ranked[:k]]) / ideal if ideal else 0.0


def reciprocal_rank(ranked: list[str], rels: dict[str, int]) -> float:
    best = max(rels.values())
    return next((1 / (i + 1) for i, d in enumerate(ranked) if rels.get(d) == best), 0.0)


def _mean(values: list[float]) -> float:
    return math.fsum(values) / len(values)


@lru_cache(maxsize=48)
def measure(cfg: Config) -> dict:
    ix = index(cfg)
    per_query = {}
    for q in QUERIES:
        ranked = [d for d, _ in ix.search(q.text)]
        per_query[q.id] = {"cls": q.cls, "text": q.text, "ndcg": ndcg(ranked, q.rels),
                           "mrr": reciprocal_rank(ranked, q.rels), "top": ranked[:3]}
    classes = {}
    for cls in dict.fromkeys(q.cls for q in QUERIES):
        rows = [r for r in per_query.values() if r["cls"] == cls]
        classes[cls] = {"queries": len(rows), "ndcg": _mean([r["ndcg"] for r in rows]),
                        "mrr": _mean([r["mrr"] for r in rows])}
    overall = {m: _mean([r[m] for r in per_query.values()]) for m in ("ndcg", "mrr")}
    return {"overall": overall, "classes": classes, "per_query": per_query}


def monthly_cost(cfg: Config) -> dict:
    gb = SCALE["documents"] * cfg.embedding_dim * 4 * SCALE["replicas"] / 1e9
    return {"vector_gb": round(gb, 1),
            "usd": round(SCALE["base_usd"] + gb * SCALE["usd_per_gb_month"])}


def review(patch: dict, base: Config = BASE) -> dict:
    cand = apply(base, patch)
    before, after = measure(base), measure(cand)
    checks = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    outside = sorted(set(patch) - KNOBS)
    check("change stays inside ranking config", not outside,
          f"also edits {', '.join(outside)}: a change cannot rewrite its own gate" if outside
          else "no gate, label or threshold edits")
    table = []
    for cls, b in before["classes"].items():
        a = after["classes"][cls]
        row = {"cls": cls, "queries": b["queries"]}
        for m in ("ndcg", "mrr"):
            row[m] = {"before": round(b[m], 3), "after": round(a[m], 3),
                      "delta": round(a[m] - b[m], 3)}
        table.append(row)
        drop_ok = (b["ndcg"] - a["ndcg"] <= THRESHOLDS["max_class_ndcg_drop"]
                   and b["mrr"] - a["mrr"] <= THRESHOLDS["max_class_mrr_drop"])
        check(f"{cls}: no regression", drop_ok,
              f"nDCG@10 {b['ndcg']:.3f} -> {a['ndcg']:.3f}, MRR {b['mrr']:.3f} -> {a['mrr']:.3f}")
    cost_before, cost = monthly_cost(base), monthly_cost(cand)
    check("projected cost inside budget", cost["usd"] <= THRESHOLDS["monthly_budget_usd"],
          f"${cost['usd']:,}/month ({cost['vector_gb']} GB of vectors), "
          f"budget ${THRESHOLDS['monthly_budget_usd']:,}")

    regressions = []
    for qid, b in before["per_query"].items():
        a = after["per_query"][qid]
        delta = a["ndcg"] - b["ndcg"]
        if delta < -0.005:
            regressions.append({"id": qid, "cls": b["cls"], "query": b["text"],
                                "before": round(b["ndcg"], 3), "after": round(a["ndcg"], 3)})
    regressions.sort(key=lambda r: r["after"] - r["before"])
    verdict = "SHIP" if all(c["ok"] for c in checks) else "BLOCK"
    return {
        "verdict": verdict,
        "patch": patch,
        "config_before": base.to_dict(),
        "config_after": cand.to_dict(),
        "overall": {m: {"before": round(before["overall"][m], 3),
                        "after": round(after["overall"][m], 3)} for m in ("ndcg", "mrr")},
        "classes": table,
        "checks": checks,
        "regressions": regressions[:8],
        "regression_count": len(regressions),
        "cost": {"before": cost_before, "after": cost},
    }


def drill(qid: str, patch: dict) -> dict:
    q = next((q for q in QUERIES if q.id == qid), None)
    if q is None:
        raise KeyError(qid)
    by_id = {p.id: p for p in PRODUCTS}

    def side(cfg: Config) -> list[dict]:
        return [{"id": d, "sku": by_id[d].sku, "title": by_id[d].title, "score": s,
                 "grade": q.rels.get(d, 0)} for d, s in index(cfg).search(q.text, 5)]

    return {"id": q.id, "query": q.text, "cls": q.cls, "before": side(BASE),
            "after": side(apply(BASE, patch))}


def solr_params(cfg: dict) -> str:
    return (f"defType=edismax\nqf=sku^{cfg['sku_boost']} title^{cfg['title_boost']} "
            f"description^{cfg['desc_boost']}\n"
            f"sow={'true' if cfg['split_part_numbers'] else 'false'}\n"
            f"synonyms={'shopper-terms.txt' if cfg['synonyms'] else 'off'}\n"
            f"hybrid.vectorWeight={cfg['vector_weight']}\nhybrid.vectorDim={cfg['embedding_dim']}")


def vespa_profile(cfg: dict) -> str:
    w = cfg["vector_weight"]
    return ("rank-profile hybrid {\n  inputs { query(q) tensor<float>(x["
            f"{cfg['embedding_dim']}]) }}\n  first-phase {{\n    expression: "
            f"{round(1 - w, 2)} * ({cfg['sku_boost']}*bm25(sku) + {cfg['title_boost']}*bm25(title) + "
            f"{cfg['desc_boost']}*bm25(description))\n              + {w} * closeness(field, embedding)\n"
            "  }\n}")
