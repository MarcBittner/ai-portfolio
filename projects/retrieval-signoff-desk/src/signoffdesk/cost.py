"""Monthly cost of the retrieval design. Every rate is an input: the defaults are examples, not a price list."""

DEFAULTS = {
    "documents": 40000,
    "tokens_per_document": 1500,
    "chunk_tokens": 300,
    "overlap_tokens": 45,
    "changed_percent_per_month": 5,
    "queries_per_month": 200000,
    "query_tokens": 30,
    "min_ocu": 2.0,
    "ocu_hour_usd": 0.24,
    "embed_usd_per_million_tokens": 0.02,
    "api_lambda_usd_per_million_requests": 6.0,
    "reembeds_per_year": 1,
}
HOURS = 730


def estimate(values):
    v = {**DEFAULTS, **values}
    if v["overlap_tokens"] >= v["chunk_tokens"]:
        raise ValueError("overlap_tokens must be smaller than chunk_tokens.")
    # Overlap is embedded twice, so it is paid for.
    factor = v["chunk_tokens"] / (v["chunk_tokens"] - v["overlap_tokens"])
    corpus_tokens = v["documents"] * v["tokens_per_document"] * factor
    rate = v["embed_usd_per_million_tokens"] / 1e6
    full = corpus_tokens * rate
    monthly = {
        "OpenSearch Serverless capacity floor": v["min_ocu"] * HOURS * v["ocu_hour_usd"],
        "Embedding changed documents": full * v["changed_percent_per_month"] / 100,
        "Embedding queries": v["queries_per_month"] * v["query_tokens"] * rate,
        "API Gateway and Lambda": v["queries_per_month"] / 1e6 * v["api_lambda_usd_per_million_requests"],
        "Re-embedding on model change (yearly, spread)": full * v["reembeds_per_year"] / 12,
    }
    total = sum(monthly.values())
    return {
        "chunks": round(corpus_tokens / v["chunk_tokens"]),
        "first_ingest_usd": round(full, 2),
        "monthly_usd": {k: round(x, 2) for k, x in monthly.items()},
        "monthly_total_usd": round(total, 2),
        "floor_share_percent": round(100 * monthly["OpenSearch Serverless capacity floor"] / total, 1) if total else 0,
    }
