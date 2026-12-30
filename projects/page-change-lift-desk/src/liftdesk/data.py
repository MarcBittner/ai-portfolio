"""Invented site: weekly search clicks per page, with past changes whose true effect is known."""
from __future__ import annotations

import math
import random
from functools import lru_cache

WEEKS = 104
POOL = 200
UPDATE_WEEK, UPDATE_LIFT = 58, 0.10

TYPES = {
    "title_rewrite": ("Title and description rewrite", 0.08),
    "internal_links": ("Internal links added", 0.05),
    "faq_block": ("Question and answer block", 0.02),
    "page_speed": ("Page speed work", 0.0),
    "translation_refresh": ("Translated pages redone", 0.12),
}


def _series(rng: random.Random, base: float, load: float, trend: float, effect: float, start: int) -> list[int]:
    out, noise = [], 0.0
    for week in range(WEEKS):
        noise = 0.5 * noise + rng.gauss(0, 0.10)
        level = math.log(base) + load * math.sin(2 * math.pi * week / 52) + noise
        if week >= UPDATE_WEEK:
            level += math.log1p(UPDATE_LIFT)
        if start is not None and week >= start:
            level += math.log1p(effect)
        if trend and start is not None and week >= start - 10:
            level += trend * (min(week, start + 4) - (start - 10))
        out.append(max(0, round(math.exp(level))))
    return out


@lru_cache(maxsize=4)
def world(seed: int = 7) -> dict:
    """series: page -> weekly clicks (None = the tracking lost that week). changes: the past releases."""
    rng = random.Random(seed)
    series: dict[str, list] = {}

    def page(name: str, effect: float = 0.0, start: int | None = None, trend: float = 0.0) -> str:
        series[name] = _series(rng, math.exp(rng.uniform(math.log(30), math.log(900))), rng.gauss(0.15, 0.06), trend, effect, start)
        return name

    pool = [page(f"/guide/{i:03d}") for i in range(POOL)]
    changes = []

    def change(key: str, kind: str, start: int, pages: int = 14, trend: float = 0.0) -> None:
        truth = TYPES[kind][1] + rng.gauss(0, 0.012)
        names = [page(f"/{key}/{i:02d}", truth, start, trend) for i in range(pages)]
        changes.append({"id": key, "type": kind, "week": start, "pages": names, "truth": truth})

    kinds = list(TYPES)
    for n, start in enumerate(range(18, 90, 4)):
        change(f"r{n + 1:02d}", kinds[n % len(kinds)], start)
    change("r19", "title_rewrite", 74, trend=0.035)
    change("r20", "faq_block", 80, pages=5)
    change("r21", "internal_links", WEEKS - 6)
    for name in rng.sample(pool, 9):
        for week in rng.sample(range(20, WEEKS), 3):
            series[name][week] = None
    return {"series": series, "pool": pool, "changes": sorted(changes, key=lambda c: c["week"])}
