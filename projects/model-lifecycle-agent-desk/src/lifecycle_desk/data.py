"""Synthetic releases for a wellness-commerce AI platform. All names and numbers are fictional."""

from __future__ import annotations

NOW_UTC_HOUR = 12

REGIONS = {
    "us": {"name": "US (Pacific)", "shift_start": 15, "shift_end": 23, "lead": "A. Reyes"},
    "cn": {"name": "China (Shanghai)", "shift_start": 1, "shift_end": 9, "lead": "L. Zhou"},
    "latam": {"name": "Latin America (Sao Paulo)", "shift_start": 11, "shift_end": 19, "lead": "M. Duarte"},
}

PROD = {"eval": 0.86, "locale": {"en": 0.88, "zh": 0.84, "es": 0.85, "pt": 0.84}, "p95_ms": 1400}

SLO = {"eval_floor": 0.82, "locale_drop": 0.03, "p95_ms": 2200, "cost_overrun": 1.0}

RELEASES = [
    {
        "id": "wellness-agent-prompt-v7", "title": "Wellness assistant prompt v7", "kind": "prompt", "stage": "staging",
        "blurb": "Better supplement-interaction wording. Eval, latency and cost are inside the limits and every region has signed.",
        "eval": 0.89, "locale": {"en": 0.91, "zh": 0.87, "es": 0.88, "pt": 0.87}, "p95_ms": 1500,
        "cost_per_1k": 4.10, "requests_month": 1_200_000, "budget_month": 6000, "touches": ["us", "latam"],
        "signoffs": {"us": True, "latam": True}, "label": "promote",
    },
    {
        "id": "catalog-rag-embedding-v3", "title": "Catalog RAG embedding model v3", "kind": "model", "stage": "staging",
        "blurb": "Larger embedding model. Retrieval quality is up, but the projected monthly spend is over the platform team budget.",
        "eval": 0.91, "locale": {"en": 0.93, "zh": 0.89, "es": 0.9, "pt": 0.89}, "p95_ms": 1800,
        "cost_per_1k": 9.80, "requests_month": 1_400_000, "budget_month": 9000, "touches": ["us", "cn", "latam"],
        "signoffs": {"us": True, "cn": True, "latam": True}, "label": "hold",
    },
    {
        "id": "review-summarizer-v4", "title": "Review summarizer v4 (canary 20%)", "kind": "model", "stage": "canary",
        "blurb": "Live canary. Overall quality looks fine, but Chinese and Portuguese reviews have dropped against production.",
        "eval": 0.85, "locale": {"en": 0.9, "zh": 0.78, "es": 0.86, "pt": 0.79}, "p95_ms": 1600,
        "cost_per_1k": 3.20, "requests_month": 900_000, "budget_month": 4000, "touches": ["us", "cn", "latam"],
        "signoffs": {"us": True, "cn": True, "latam": True}, "label": "rollback",
    },
    {
        "id": "recommendation-rerank-v2", "title": "Recommendation reranker v2", "kind": "model", "stage": "staging",
        "blurb": "Numbers are clean, but the China reviewer has not signed and no one in that region is on shift for 13 hours.",
        "eval": 0.88, "locale": {"en": 0.9, "zh": 0.86, "es": 0.87, "pt": 0.86}, "p95_ms": 1700,
        "cost_per_1k": 2.60, "requests_month": 2_000_000, "budget_month": 6000, "touches": ["us", "cn"],
        "signoffs": {"us": True, "cn": False}, "label": "hold",
    },
    {
        "id": "gift-guide-generator-v1", "title": "Gift guide generator v1", "kind": "prompt", "stage": "staging",
        "blurb": "Slow: p95 latency is over the service limit, though quality and cost are fine.",
        "eval": 0.87, "locale": {"en": 0.89, "zh": 0.85, "es": 0.86, "pt": 0.85}, "p95_ms": 2900,
        "cost_per_1k": 5.00, "requests_month": 500_000, "budget_month": 4000, "touches": ["us"],
        "signoffs": {"us": True}, "label": "hold",
    },
    {
        "id": "search-query-rewriter-v5", "title": "Search query rewriter v5 (canary 10%)", "kind": "model", "stage": "canary",
        "blurb": "Live canary, headline eval is under the floor and falling.",
        "eval": 0.78, "locale": {"en": 0.81, "zh": 0.77, "es": 0.78, "pt": 0.77}, "p95_ms": 1500,
        "cost_per_1k": 1.90, "requests_month": 3_000_000, "budget_month": 7000, "touches": ["us", "cn", "latam"],
        "signoffs": {"us": True, "cn": True, "latam": True}, "label": "rollback",
    },
    {
        "id": "ingredient-checker-v3", "title": "Ingredient checker v3", "kind": "model", "stage": "staging",
        "blurb": "Inside every limit; only the Latin America reviewer has yet to sign, and that region is on shift now.",
        "eval": 0.9, "locale": {"en": 0.92, "zh": 0.88, "es": 0.89, "pt": 0.88}, "p95_ms": 1300,
        "cost_per_1k": 2.10, "requests_month": 800_000, "budget_month": 3000, "touches": ["us", "latam"],
        "signoffs": {"us": True, "latam": False}, "label": "hold",
    },
    {
        "id": "returns-triage-agent-v2", "title": "Returns triage agent v2", "kind": "prompt", "stage": "staging",
        "blurb": "Small, cheap and clean. Ready.",
        "eval": 0.88, "locale": {"en": 0.9, "zh": 0.86, "es": 0.87, "pt": 0.86}, "p95_ms": 1100,
        "cost_per_1k": 1.40, "requests_month": 600_000, "budget_month": 2000, "touches": ["us"],
        "signoffs": {"us": True}, "label": "promote",
    },
]

BY_ID = {r["id"]: r for r in RELEASES}
