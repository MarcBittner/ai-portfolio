"""Seed services for the synthetic cafe-business platform (all invented)."""

from __future__ import annotations

REGION = "us-east-1"
ENVS = ("dev", "staging", "prod")

PRESETS: dict[str, dict] = {
    "order-sync": {
        "label": "Mobile ordering",
        "description": "order-sync service: consumes mobile-order events, writes to Postgres, "
                       "99.9% availability",
        "name": "order-sync", "language": "go", "http": True, "db": True,
        "queue": True, "cache": False, "peak_rps": 260, "pod_rps": 70,
    },
    "supplier-catalog": {
        "label": "Supply catalog",
        "description": "supplier-catalog API in Node: wholesale items and prices for cafes, "
                       "cached in Redis, 99.9% availability",
        "name": "supplier-catalog", "language": "node", "http": True, "db": False,
        "queue": False, "cache": True, "peak_rps": 180, "pod_rps": 60,
    },
    "delivery-routes": {
        "label": "Delivery-route worker",
        "description": "delivery-routes worker in Python: reads route requests from a queue and "
                       "plans morning delivery runs, 99.9% availability",
        "name": "delivery-routes", "language": "python", "http": False, "db": False,
        "queue": True, "cache": False, "peak_rps": 120, "pod_rps": 30,
    },
}

DEFAULT_PROMPT = PRESETS["order-sync"]["description"]
