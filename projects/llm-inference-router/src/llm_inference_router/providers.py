"""Provider catalogue. Prices, speeds and skills are synthetic profiles, not vendor data."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

TASKS = ("classify", "extract", "summarize", "codegen", "reason")
EXPECTED_OUT = {"classify": 8, "extract": 60, "summarize": 120, "codegen": 250, "reason": 180}
PREFIX_DISCOUNT = 0.9


@dataclass(frozen=True)
class Provider:
    id: str
    cloud: str
    price_in: float
    price_out: float
    base_ms: int
    tok_s: int
    skill: dict


CATALOGUE = (
    Provider(
        "cloud-a/frontier-xl",
        "cloud-a",
        5.00,
        15.00,
        900,
        60,
        {"classify": 0.97, "extract": 0.96, "summarize": 0.95, "codegen": 0.93, "reason": 0.94},
    ),
    Provider(
        "cloud-b/standard-l",
        "cloud-b",
        2.00,
        6.00,
        600,
        90,
        {"classify": 0.95, "extract": 0.92, "summarize": 0.90, "codegen": 0.84, "reason": 0.82},
    ),
    Provider(
        "cloud-a/standard-m",
        "cloud-a",
        0.80,
        2.40,
        450,
        110,
        {"classify": 0.93, "extract": 0.88, "summarize": 0.85, "codegen": 0.70, "reason": 0.66},
    ),
    Provider(
        "cloud-b/lite-s",
        "cloud-b",
        0.15,
        0.60,
        250,
        180,
        {"classify": 0.91, "extract": 0.80, "summarize": 0.74, "codegen": 0.45, "reason": 0.40},
    ),
    Provider(
        "edge/local-3b",
        "edge",
        0.02,
        0.05,
        150,
        40,
        {"classify": 0.86, "extract": 0.68, "summarize": 0.60, "codegen": 0.30, "reason": 0.25},
    ),
)
BY_ID = {p.id: p for p in CATALOGUE}
BASELINE = "cloud-a/frontier-xl"


def cost_usd(p: Provider, tokens_in: int, tokens_out: int, cached_in: int = 0) -> float:
    billed_in = tokens_in - cached_in * PREFIX_DISCOUNT
    return (billed_in * p.price_in + tokens_out * p.price_out) / 1_000_000


def latency_ms(p: Provider, tokens_out: int) -> int:
    return p.base_ms + round(tokens_out / p.tok_s * 1000)


def unit(*parts: object) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:6], "big") / 2**48
