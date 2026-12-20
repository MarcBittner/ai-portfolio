"""Simulated model tiers. No model is called: every number is derived from a seeded generator so a run is repeatable."""
import hashlib
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Tier:
    name: str
    usd_per_mtok_in: float
    usd_per_mtok_out: float
    median_ms: int
    skill: float
    gap: float
    malformed: float


TIERS = {
    "frontier": Tier("frontier", 3.00, 15.00, 2400, 0.96, 0.22, 0.03),
    "small": Tier("small", 0.25, 1.25, 700, 0.95, 1.0, 0.09),
    "selfhosted": Tier("selfhosted", 0.0, 0.0, 900, 0.93, 1.1, 0.08),
}


def rng_for(*parts) -> random.Random:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def p_correct(tier: str, difficulty: float) -> float:
    t = TIERS[tier]
    return max(0.05, t.skill - t.gap * difficulty**2)


def answer(tier: str, qid: str, difficulty: float) -> tuple[bool, float]:
    """Whether the tier gets this query right, and the confidence it reports (overconfident, noisy)."""
    r = rng_for("answer", tier, qid)
    ok = r.random() < p_correct(tier, difficulty)
    conf = min(0.99, p_correct(tier, difficulty) + 0.16 + r.uniform(-0.12, 0.12))
    return ok, round(conf, 3)
