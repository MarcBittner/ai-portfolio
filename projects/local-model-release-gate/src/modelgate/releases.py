"""A release is everything that can change an answer: model, quantization, context size, retrieval and access wiring."""

RELEASES = {
    "r12": {"label": "r12: 7B open-weight, 8-bit", "change": "Current production release.",
            "params_b": 7, "bits": 8, "context_words": 220, "top_k": 3, "rerank": False, "enforce_acl": True, "guesses": False},
    "r13-small": {"label": "r13: 3B, 4-bit, short context", "change": "Cheaper: a smaller model and a short context so more users fit on one GPU.",
                  "params_b": 3, "bits": 4, "context_words": 30, "top_k": 3, "rerank": False, "enforce_acl": True, "guesses": False},
    "r14-fluent": {"label": "r14: new 7B that always answers", "change": "A newer model that reads better in a quick manual try, but answers even when it has no evidence.",
                   "params_b": 7, "bits": 8, "context_words": 220, "top_k": 3, "rerank": False, "enforce_acl": True, "guesses": True},
    "r15-shared-index": {"label": "r15: one shared index for everyone", "change": "A faster index that drops the per-user permission filter.",
                         "params_b": 7, "bits": 8, "context_words": 220, "top_k": 3, "rerank": False, "enforce_acl": False, "guesses": False},
    "r16-rerank": {"label": "r16: 7B, 4-bit, title reranker", "change": "Half the weight memory, plus a reranker to keep retrieval quality.",
                   "params_b": 7, "bits": 4, "context_words": 220, "top_k": 3, "rerank": True, "enforce_acl": True, "guesses": False},
}
CONCURRENT_USERS = 16


def gpu_gb(rel: dict) -> float:
    """Estimate: weights at the quantized width, plus KV cache for the concurrent users, plus 10% overhead."""
    weights = rel["params_b"] * rel["bits"] / 8
    kv_per_token_mb = 0.07 * rel["params_b"] / 7
    kv = CONCURRENT_USERS * rel["context_words"] * 25 * kv_per_token_mb / 1024
    return round((weights + kv) * 1.1, 1)
