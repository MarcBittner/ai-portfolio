"""Made-up eligibility spans and claim lines for twelve months."""
import random
from functools import lru_cache

MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]
PLANS = ["HMO-A", "PPO-B", "DUAL-C"]


@lru_cache(maxsize=1)
def sample():
    rng = random.Random(7)
    spans, claims = [], []
    for n in range(1, 601):
        member = f"M{n:04d}"
        plan = "" if n % 53 == 0 else rng.choice(PLANS)
        start = rng.choice([1, 1, 1, 2, 4])
        end = rng.choice([12, 12, 12, 9, 11])
        spans.append((member, plan, start, end))
        if n % 11 == 0:  # the payer sends a second, overlapping span after a renewal
            spans.append((member, plan, max(start, 6), end))
    for n in range(1, 3001):
        member, plan, start, end = rng.choice(spans)
        claim = f"C{n:05d}"
        month = rng.randint(start, end)
        received = f"2026-01-{rng.randint(2, 20):02d}"
        cents = rng.randint(2_000, 90_000) * 10 + rng.choice([1, 3, 7, 9])
        if n % 41 == 0:
            cents += 40_000_000
        claims.append((claim, member, month, received, cents))
        if n % 37 == 0:  # corrected the same day: same claim, same received date, other amount
            claims.append((claim, member, month, received, cents - 1_500))
    return spans, [(i, *row) for i, row in enumerate(claims, 1)]
