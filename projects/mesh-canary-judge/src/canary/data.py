"""Synthetic canary windows for a customer-path service behind an Istio mesh. Deterministic per (kind, seed)."""

from __future__ import annotations

import math
import random

MINUTES = 10
SERVICE = "checkout-api"
NAMESPACE = "care"
SLO = 99.5

BASE = {"err": 0.002, "p95": 240.0, "r503": 0.004, "cpu": 38.0, "plaintext": 0.0, "retries": 0.04}

KINDS = {
    "clean": {"title": "Clean release", "weight": 25, "total": 400, "canary": {},
              "change": {"kind": "image", "summary": "Connection-pool tuning and a faster eligibility lookup", "ref_from": "rel-418", "ref_to": "rel-419", "migration": None}},
    "cpu-bloat": {"title": "New serializer doubles CPU per request", "weight": 25, "total": 400, "canary": {"cpu": 86.0},
                  "change": {"kind": "image", "summary": "Swaps the JSON serializer for a reflection-based one", "ref_from": "rel-418", "ref_to": "rel-420", "migration": None}},
    "mtls-off": {"title": "Chart change drops STRICT mTLS", "weight": 25, "total": 400, "canary": {"plaintext": 0.008},
                 "change": {"kind": "chart", "summary": "Helm chart refactor moves the PeerAuthentication into a values flag", "ref_from": "chart-3.4.0", "ref_to": "chart-3.5.0", "migration": None}},
    "peak-surge": {"title": "Peak traffic event hits both versions", "weight": 25, "total": 1500,
                   "both": {"err": 0.04, "r503": 0.05, "p95": 900.0}, "canary": {},
                   "change": {"kind": "image", "summary": "Small fix to the order confirmation copy", "ref_from": "rel-418", "ref_to": "rel-421", "migration": None}},
    "thin-window": {"title": "First 1% mesh step, too few samples", "weight": 1, "total": 400, "canary": {"err": 0.02},
                    "change": {"kind": "image", "summary": "First canary step of a pricing-service client change", "ref_from": "rel-418", "ref_to": "rel-422", "migration": None}},
    "bad-migration": {"title": "Errors after a one-way schema change", "weight": 25, "total": 400, "canary": {"err": 0.03, "p95": 420.0},
                      "change": {"kind": "image", "summary": "Splits the subscriptions table into two", "ref_from": "rel-418", "ref_to": "rel-423",
                                 "migration": {"id": "0042_split_subscriptions", "reversible": False}}},
}


def _count(rng: random.Random, n: int, p: float) -> int:
    if p <= 0 or n <= 0:
        return 0
    mean, sd = n * p, math.sqrt(n * p * (1 - p))
    return max(0, min(n, round(rng.gauss(mean, sd))))


def _arm(rng: random.Random, n_total: int, share: float, rates: dict) -> list[dict]:
    rows = []
    for _ in range(MINUTES):
        n = max(1, round(n_total * share * rng.uniform(0.92, 1.08)))
        rows.append({
            "n": n,
            "err": _count(rng, n, rates["err"]),
            "p95": round(rates["p95"] * rng.uniform(0.94, 1.06)),
            "r503": _count(rng, n, rates["r503"]),
            "cpu_ms": round(n * rates["cpu"] * rng.uniform(0.96, 1.04)),
            "plaintext": _count(rng, n, rates["plaintext"]),
            "retries": _count(rng, n, rates["retries"]),
        })
    return rows


def generate(kind: str, seed: int = 1) -> dict:
    spec = KINDS[kind]
    rng = random.Random(f"{kind}:{seed}")
    w = spec["weight"] / 100
    base_rates = {**BASE, **spec.get("both", {})}
    can_rates = {**base_rates, **spec["canary"]}
    return {"id": kind, "title": spec["title"], "service": SERVICE, "namespace": NAMESPACE, "slo": SLO, "weight": spec["weight"],
            "change": spec["change"],
            "baseline": _arm(rng, spec["total"], 1 - w, base_rates),
            "canary": _arm(rng, spec["total"], w, can_rates)}


SAMPLES = {k: {"title": v["title"]} for k, v in KINDS.items()}
