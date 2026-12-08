"""Pure routing: same inputs always give the same ranking, which is what makes replay possible."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .providers import CATALOGUE, EXPECTED_OUT, cost_usd, latency_ms

OBJECTIVES = {
    "balanced": {"floor": 0.70, "wc": 0.35, "wl": 0.15},
    "cheapest": {"floor": 0.60, "wc": 0.90, "wl": 0.00},
    "fastest": {"floor": 0.60, "wc": 0.00, "wl": 0.90},
    "quality": {"floor": 0.90, "wc": 0.05, "wl": 0.02},
}

_HINTS = (
    (
        "codegen",
        re.compile(
            r"\b(write|generate|implement|fix)\b.*\b(code|function|config|pipeline|regex|script|query)\b|```",
            re.I | re.S,
        ),
    ),
    ("classify", re.compile(r"\b(classify|categori[sz]e|label|severity|is this)\b", re.I)),
    ("extract", re.compile(r"\b(extract|parse|pull out|list the fields|which fields)\b", re.I)),
    ("summarize", re.compile(r"\b(summari[sz]e|tl;?dr|recap|incident report)\b", re.I)),
)


def classify_task(prompt: str) -> str:
    for task, rx in _HINTS:
        if rx.search(prompt):
            return task
    return "reason"


def estimate_tokens(text: str) -> int:
    return max(1, -(-len(text) // 4))


@dataclass(frozen=True)
class Candidate:
    provider: str
    quality: float
    cost: float
    latency_ms: int
    utility: float
    eligible: bool
    note: str

    def as_dict(self) -> dict:
        return {
            "provider": self.provider,
            "quality": round(self.quality, 3),
            "cost_usd": round(self.cost, 8),
            "latency_ms": self.latency_ms,
            "utility": round(self.utility, 4),
            "eligible": self.eligible,
            "note": self.note,
        }


def rank(task: str, tokens_in: int, quality: dict, objective: str, excluded: dict) -> list[Candidate]:
    """quality: {provider: {task: score}}; excluded: {provider: reason} (open circuit breakers)."""
    obj = OBJECTIVES[objective]
    tokens_out = EXPECTED_OUT[task]
    rows = []
    for p in CATALOGUE:
        rows.append((p, quality[p.id][task], cost_usd(p, tokens_in, tokens_out), latency_ms(p, tokens_out)))
    live = [r for r in rows if r[0].id not in excluded]
    pool = [r for r in live if r[1] >= obj["floor"]]
    if not pool and live:
        pool = [max(live, key=lambda r: (r[1], r[0].id))]
    max_c = max((r[2] for r in pool), default=1) or 1
    max_l = max((r[3] for r in pool), default=1) or 1
    pool_ids = {r[0].id for r in pool}
    out = []
    for p, q, c, lat in rows:
        if p.id in excluded:
            out.append(Candidate(p.id, q, c, lat, -9.0, False, f"excluded: {excluded[p.id]}"))
        elif p.id not in pool_ids:
            out.append(Candidate(p.id, q, c, lat, -1.0, False, f"quality {q:.2f} below floor {obj['floor']:.2f}"))
        else:
            u = q - obj["wc"] * c / max_c - obj["wl"] * lat / max_l
            out.append(Candidate(p.id, q, c, lat, u, True, "meets floor"))
    out.sort(key=lambda c: (-c.utility, c.provider))
    return out


def chosen(ranking: list[Candidate]) -> str | None:
    return next((c.provider for c in ranking if c.eligible), None)
