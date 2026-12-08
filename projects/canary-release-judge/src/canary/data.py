"""Synthetic canary windows for an LLM-backed tax assistant. Deterministic per (kind, seed)."""

from __future__ import annotations

import math
import random

MINUTES = 10
SERVICE = "tax-assistant-api"
SLO = 99.5

BASE = {"err": 0.002, "p95": 820.0, "r429": 0.004, "tok": 1900.0, "pii": 0.0, "uncited": 0.04}

KINDS = {
    "clean": {"title": "Clean release", "weight": 25, "total": 400, "canary": {},
              "change": {"kind": "image", "summary": "Dependency bumps and a faster citation lookup", "ref_from": "rel-418", "ref_to": "rel-419", "migration": None}},
    "token-bloat": {"title": "Prompt change doubles token use", "weight": 25, "total": 400, "canary": {"tok": 4300.0},
                    "change": {"kind": "prompt", "summary": "New system prompt with the full filing-rules preamble", "ref_from": "prompt-v31", "ref_to": "prompt-v32", "migration": None}},
    "pii-leak": {"title": "Redaction misses in the new image", "weight": 25, "total": 400, "canary": {"pii": 0.008},
                 "change": {"kind": "image", "summary": "New document parser ahead of the redaction step", "ref_from": "rel-418", "ref_to": "rel-420", "migration": None}},
    "deadline-surge": {"title": "Filing-deadline surge hits both arms", "weight": 25, "total": 1500,
                       "both": {"err": 0.04, "r429": 0.05, "p95": 2100.0}, "canary": {},
                       "change": {"kind": "image", "summary": "Small fix to the answer formatter", "ref_from": "rel-418", "ref_to": "rel-421", "migration": None}},
    "thin-window": {"title": "Only 1% of traffic, too few samples", "weight": 1, "total": 400, "canary": {"err": 0.02},
                    "change": {"kind": "image", "summary": "First canary step of a model-router change", "ref_from": "rel-418", "ref_to": "rel-422", "migration": None}},
    "bad-migration": {"title": "Errors after a one-way schema change", "weight": 25, "total": 400, "canary": {"err": 0.03, "p95": 1400.0},
                      "change": {"kind": "image", "summary": "Splits the filings table into two", "ref_from": "rel-418", "ref_to": "rel-423",
                                 "migration": {"id": "0042_split_filings", "reversible": False}}},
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
            "r429": _count(rng, n, rates["r429"]),
            "tokens": round(n * rates["tok"] * rng.uniform(0.96, 1.04)),
            "pii": _count(rng, n, rates["pii"]),
            "uncited": _count(rng, n, rates["uncited"]),
        })
    return rows


def generate(kind: str, seed: int = 1) -> dict:
    spec = KINDS[kind]
    rng = random.Random(f"{kind}:{seed}")
    w = spec["weight"] / 100
    base_rates = {**BASE, **spec.get("both", {})}
    can_rates = {**base_rates, **spec["canary"]}
    return {"id": kind, "title": spec["title"], "service": SERVICE, "slo": SLO, "weight": spec["weight"],
            "change": spec["change"],
            "baseline": _arm(rng, spec["total"], 1 - w, base_rates),
            "canary": _arm(rng, spec["total"], w, can_rates)}


SAMPLES = {k: {"title": v["title"]} for k, v in KINDS.items()}
