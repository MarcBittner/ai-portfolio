"""Outcome-reward learning loop: seeded random search over the policy parameters.

Training seeds (100+) are disjoint from the benchmark seeds (0-9).
"""

import random

from ptbench.agents import Params, Scripted
from ptbench.sim import FAMILIES, Env

TRAIN_SEEDS = tuple(range(100, 112))
CANDIDATES = 80


def outcome_return(params: Params, family: str, seed: int) -> float:
    env = Env(family, seed)
    agent = Scripted("learned", family, seed, params)
    obs = env.reset()
    while not env.done:
        obs, *_ = env.step(agent.act(obs))
    return env.ret


def objective(params: Params) -> float:
    rets = [outcome_return(params, f, s) for f in FAMILIES for s in TRAIN_SEEDS]
    return sum(rets) / len(rets)


def sample(rng: random.Random) -> Params:
    return Params(lab_every=rng.randint(1, 4), nudge_below=round(rng.uniform(0.5, 0.95), 2),
                  coach_below=round(rng.uniform(0.3, 0.7), 2),
                  dose_trigger=round(rng.uniform(0.0, 0.8), 2),
                  dose_cooldown=rng.randint(1, 3), respect_history=rng.random() < 0.5)


_cache: dict | None = None


def train() -> dict:
    global _cache
    if _cache is None:
        from ptbench.agents import PROTOCOL
        rng = random.Random("learning-loop")
        base = objective(PROTOCOL)
        best, best_score, curve = PROTOCOL, base, []
        for i in range(CANDIDATES):
            cand = sample(rng)
            score = objective(cand)
            if score > best_score:
                best, best_score = cand, score
            curve.append({"candidate": i + 1, "best_so_far": round(best_score, 3)})
        _cache = {"best": best, "best_params": best.as_dict(), "protocol_score": round(base, 3),
                  "best_score": round(best_score, 3), "curve": curve,
                  "train_seeds": [TRAIN_SEEDS[0], TRAIN_SEEDS[-1]], "candidates": CANDIDATES,
                  "episodes_per_candidate": len(FAMILIES) * len(TRAIN_SEEDS)}
    return _cache
