"""Five synthetic customers. Each is a corpus, an index configuration, the query they send
and what they expect. One is healthy; four carry one injected fault each. The fault is
stored only as the `fault` label that the eval scores against; the diagnoser never reads it."""

from __future__ import annotations

from functools import lru_cache

from vsearch_agent import corpus
from vsearch_agent.engine import NORMALIZED_TOKENIZER, Index, run_query

CLUSTERS = 12
RAW_TOKENIZER = {"lowercase": False, "split": "whitespace", "stem": False}
KINDS = ["healthy", "post_filter_starvation", "metric_mismatch", "fts_tokenizer",
         "overfetch_payload"]

BASE_CFG = {"metric": "cosine_distance", "normalized": True, "clusters": CLUSTERS,
            "tokenizer": NORMALIZED_TOKENIZER}


def _healthy(seed: int) -> dict:
    return {
        "id": "docs-search", "channel": "#customer-docs", "fault": "healthy",
        "title": "Docs search, new integration",
        "message": "Hi! We just wired semantic search into our docs site. Results for "
                   "\"how do I rotate a token\" look right to us but we want a second pair of "
                   "eyes before launch, and a docs example for our own team.",
        "docs": corpus.topic_docs(seed), "index": dict(BASE_CFG),
        "query": {"mode": "vector", "text": "how to rotate an expired token for login",
                  "top_k": 10, "filters": {"lang": "en"}, "nprobe": 6, "filter_mode": "pre",
                  "include_attributes": ["title"]},
        "expect": {"min_results": 10, "metric": "cosine_distance", "warm_ms": 100,
                   "cold_ms": 300},
        "env": {"namespace_idle_hours": 1, "client": "python 3.11, requests"},
        "naive": {"query": {"nprobe": 1}},
    }


def _starvation(seed: int) -> dict:
    return {
        "id": "tenant-filter", "channel": "#customer-tenants", "fault": "post_filter_starvation",
        "title": "Per-tenant search returns almost nothing",
        "message": "Searching for a tenant's own notes returns 3 results instead of 10, even "
                   "though that tenant has plenty of matching notes. Other tenants look fine. "
                   "We ask for 10 and filter on tenant.",
        "docs": corpus.topic_docs(seed, tenants=30, special_tenant="t07",
                                  special_topic="billing", special_count=24),
        "index": dict(BASE_CFG),
        "query": {"mode": "vector", "text": "refund for a duplicate invoice charge", "top_k": 10,
                  "filters": {"tenant": "t07"}, "nprobe": 3, "filter_mode": "post",
                  "include_attributes": ["title"]},
        "expect": {"min_results": 10, "metric": "cosine_distance", "warm_ms": 100,
                   "cold_ms": 300},
        "env": {"namespace_idle_hours": 2, "client": "python 3.11, httpx"},
        "naive": {"query": {"nprobe": 6}},
    }


def _metric(seed: int) -> dict:
    return {
        "id": "wrong-ranking", "channel": "#customer-ranking", "fault": "metric_mismatch",
        "title": "Results are relevant-looking but wrong",
        "message": "Our top results for \"refund policy for annual plans\" are tiny stub "
                   "pages. The pages we expect are on page two, and sometimes missing. We "
                   "embed with the same model on write and on query.",
        "docs": corpus.short_and_long_docs(seed),
        "index": {**BASE_CFG, "metric": "euclidean_squared", "normalized": False},
        "query": {"mode": "vector", "text": "refund policy for annual plan renewal charge",
                  "top_k": 10, "filters": {}, "nprobe": 6, "filter_mode": "post",
                  "include_attributes": ["title"]},
        "expect": {"min_results": 10, "metric": "cosine_distance", "warm_ms": 100,
                   "cold_ms": 300},
        "env": {"namespace_idle_hours": 3, "client": "typescript, node 20"},
        "naive": {"query": {"nprobe": 12}},
    }


def _fts(seed: int) -> dict:
    return {
        "id": "missing-matches", "channel": "#customer-helpcenter", "fault": "fts_tokenizer",
        "title": "Full-text search misses the obvious article",
        "message": "Searching \"reset password\" never returns the article titled "
                   "\"Resetting passwords\" (a0000). Searching the exact title works. "
                   "Same for \"alert\" and \"Alerts (beta)\".",
        "docs": corpus.article_docs(seed), "index": {**BASE_CFG, "tokenizer": RAW_TOKENIZER},
        "query": {"mode": "fts", "text": "reset password", "top_k": 10, "filters": {},
                  "include_attributes": ["title"]},
        "expect": {"must_include": ["a0000"], "min_results": 1, "warm_ms": 100, "cold_ms": 300},
        "env": {"namespace_idle_hours": 1, "client": "python 3.11, requests"},
        "naive": {"index": {"tokenizer": {**RAW_TOKENIZER, "lowercase": True}}},
    }


def _slow(seed: int) -> dict:
    return {
        "id": "slow-queries", "channel": "#customer-latency", "fault": "overfetch_payload",
        "title": "Queries take over a second",
        "message": "Our search box feels slow: about 800 ms, and the first query of the "
                   "morning is much worse. We only show 10 results, but we pull 500 so we can "
                   "re-rank on our side, with every attribute.",
        "docs": corpus.topic_docs(seed, long_body=12), "index": dict(BASE_CFG),
        "query": {"mode": "vector", "text": "alert threshold for a slow dashboard query",
                  "top_k": 500, "filters": {}, "nprobe": 12, "filter_mode": "post",
                  "include_attributes": "all"},
        "expect": {"min_results": 10, "metric": "cosine_distance", "warm_ms": 100,
                   "cold_ms": 300},
        "env": {"namespace_idle_hours": 14, "client": "python 3.11, httpx"},
        "naive": {"query": {"nprobe": 4}},
    }


BUILDERS = {"healthy": _healthy, "post_filter_starvation": _starvation,
            "metric_mismatch": _metric, "fts_tokenizer": _fts, "overfetch_payload": _slow}


def build(kind: str, seed: int = 0) -> dict:
    c = BUILDERS[kind](seed)
    c["seed"] = seed
    return c


@lru_cache(maxsize=64)
def _cached(kind: str, seed: int) -> dict:
    return build(kind, seed)


def customer(kind: str, seed: int = 0) -> dict:
    return _cached(kind, seed)


GUIDED = [BUILDERS[k](0)["id"] for k in KINDS]
KIND_BY_ID = {BUILDERS[k](0)["id"]: k for k in KINDS}


_indexes: dict[str, Index] = {}


def index_for(cust: dict, cfg: dict | None = None) -> Index:
    import json
    cfg = cfg or cust["index"]
    key = f"{cust['id']}|{cust['seed']}|{json.dumps(cfg, sort_keys=True)}"
    if key not in _indexes:
        if len(_indexes) > 40:
            _indexes.pop(next(iter(_indexes)))
        _indexes[key] = Index(cust["docs"], cfg)
    return _indexes[key]


def search(cust: dict, query: dict, cfg: dict | None = None) -> dict:
    return run_query(index_for(cust, cfg), query)
