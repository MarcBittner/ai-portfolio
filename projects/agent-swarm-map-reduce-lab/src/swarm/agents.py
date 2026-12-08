"""Simulated worker agents. A worker only sees its shard, so a violation whose evidence is split across shards cannot be found.

Within a shard, whether it is found is a seeded coin: the same (seed, agent, record) always gives the same answer, so a run is
reproducible regardless of scheduling order. Tier numbers are stated assumptions, not measurements of any real model.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .policy import CLASSES, Rec, Violation


@dataclass(frozen=True)
class Tier:
    name: str
    recall: float
    fp_plain: float
    fp_lookalike: float
    usd_per_1k_tokens: float
    seconds: float


TIERS = {
    "small": Tier("small", 0.72, 0.004, 0.08, 0.0003, 3.0),
    "large": Tier("large", 0.93, 0.0004, 0.01, 0.0040, 9.0),
}
VERIFY_ACCEPT_TRUE = 0.97
VERIFY_ACCEPT_FALSE = 0.03
TOKENS_PER_RECORD = 38
VERIFY_TOKENS = 220
CONTEXT_COMFORT = 40
CONTEXT_PENALTY = 0.004


def coin(*parts: object) -> float:
    h = hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") / 2**64


def lookalike(r: Rec) -> bool:
    return "approved" in r.memo or "monthly plan" in r.memo or (r.cat == "meals" and r.amount > 60)


@dataclass
class AgentResult:
    agent_id: str
    tier: str
    flagged: list[tuple[str, str]]
    tokens: int
    seconds: float

    @property
    def usd(self) -> float:
        return self.tokens / 1000 * TIERS[self.tier].usd_per_1k_tokens


def run_agent(seed: int, agent_id: str, tier_name: str, shard: list[Rec], truth: dict[str, Violation]) -> AgentResult:
    tier = TIERS[tier_name]
    visible = {r.id for r in shard}
    recall = tier.recall * max(0.4, 1 - CONTEXT_PENALTY * max(0, len(shard) - CONTEXT_COMFORT))
    flagged: list[tuple[str, str]] = []
    for r in shard:
        v = truth.get(r.id)
        if v is not None:
            if all(e in visible for e in v.evidence) and coin(seed, agent_id, r.id) < recall:
                flagged.append((r.id, v.cls))
        else:
            fp = tier.fp_lookalike if lookalike(r) else tier.fp_plain
            if coin(seed, agent_id, r.id) < fp:
                flagged.append((r.id, CLASSES[int(coin(seed, agent_id, r.id, "cls") * len(CLASSES))]))
    tokens = len(shard) * TOKENS_PER_RECORD + 25 * len(flagged)
    return AgentResult(agent_id, tier_name, flagged, tokens, tier.seconds * (0.5 + len(shard) / 100))


def verify(seed: int, rec_id: str, truth: dict[str, Violation]) -> bool:
    accept = VERIFY_ACCEPT_TRUE if rec_id in truth else VERIFY_ACCEPT_FALSE
    return coin(seed, "verify", rec_id) < accept
