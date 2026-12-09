"""Agents propose configs, run a few seeds, and claim a win when they beat the baseline by a margin. A reviewer replicates every claim on
fresh seeds the claimant never saw. Only replicated claims reach the verified leaderboard."""

from __future__ import annotations

import hashlib
import random

from . import sim

CLAIM_MARGIN = 0.0
REVIEW_SEEDS = 24
Z = 1.96

AGENTS = (
    {"id": "ml-scientist-1", "kind": "explorer", "seeds": 1},
    {"id": "ml-scientist-2", "kind": "refiner", "seeds": 1},
    {"id": "ml-scientist-3", "kind": "explorer", "seeds": 3},
    {"id": "ml-scientist-4", "kind": "refiner", "seeds": 3},
)
ROUNDS = 6


def _random_config(rng: random.Random) -> sim.Config:
    k = rng.randint(2, 5)
    return sim.Config(sim.normalise(rng.sample(sim.BLOCKS, k)), rng.choice(sim.ALPHAS))


def _mutate(cfg: sim.Config, rng: random.Random) -> sim.Config:
    if rng.random() < 0.25:
        return sim.Config(cfg.blocks, rng.choice([a for a in sim.ALPHAS if a != cfg.alpha]))
    b = rng.choice(sim.BLOCKS)
    blocks = [x for x in cfg.blocks if x != b] if b in cfg.blocks else [*cfg.blocks, b]
    return sim.Config(sim.normalise(blocks or ["lin"]), cfg.alpha)


def review(cfg: sim.Config) -> dict:
    seeds = list(range(sim.REVIEW_SEED0, sim.REVIEW_SEED0 + REVIEW_SEEDS))
    ev = sim.paired(cfg, seeds)
    low = ev["delta"] - Z * ev["se"]
    ev["ci_low"] = round(low, 4)
    ev["ci_high"] = round(ev["delta"] + Z * ev["se"], 4)
    ev["replicates"] = low > 0
    return ev


def _claim_id(cfg: sim.Config, seeds: list[int]) -> str:
    return hashlib.sha256(f"{cfg.blocks}|{cfg.alpha}|{seeds}".encode()).hexdigest()[:8]


def attempt(agent: str, cfg: sim.Config, n_seeds: int, rng: random.Random, rnd: int) -> dict:
    seeds = [rng.randrange(1, 90_000) for _ in range(n_seeds)]
    ev = sim.paired(cfg, seeds)
    claimed = ev["delta"] > CLAIM_MARGIN
    return {"agent": agent, "round": rnd, "blocks": list(cfg.blocks), "alpha": cfg.alpha, "text": cfg.text(), "evidence": ev,
            "claimed": claimed, "evidence_id": _claim_id(cfg, seeds)}


def run(seed: int = 13) -> dict:
    attempts: list[dict] = []
    for rnd in range(1, ROUNDS + 1):
        claimed_so_far = [a for a in attempts if a["claimed"]]
        for idx, ag in enumerate(AGENTS):
            rng = random.Random(f"{seed}-{rnd}-{idx}")
            if ag["kind"] == "refiner" and claimed_so_far:
                top = max(claimed_so_far, key=lambda a: a["evidence"]["delta"])
                cfg = _mutate(sim.Config(tuple(top["blocks"]), top["alpha"]), rng)
            else:
                cfg = _random_config(rng)
            attempts.append(attempt(ag["id"], cfg, ag["seeds"], rng, rnd))
    claims = []
    for a in attempts:
        if not a["claimed"]:
            continue
        a["review"] = review(sim.Config(tuple(a["blocks"]), a["alpha"]))
        a["verdict"] = "verified" if a["review"]["replicates"] else "rejected"
        claims.append(a)
    for i, c in enumerate(claims, 1):
        c["claim_id"] = f"C-{i:03d}"
    verified = sorted((c for c in claims if c["verdict"] == "verified"), key=lambda c: -c["review"]["delta"])
    claimed_board = sorted(claims, key=lambda c: -c["evidence"]["delta"])
    return {"agents": [dict(a) for a in AGENTS], "rounds": ROUNDS, "attempts": attempts, "claims": claims,
            "claimed_board": claimed_board, "verified_board": verified,
            "counts": {"attempts": len(attempts), "claims": len(claims), "verified": len(verified),
                       "rejected": len(claims) - len(verified)}}


def single_seed_rejected(res: dict) -> tuple[int, int]:
    one = [c for c in res["claims"] if len(c["evidence"]["seeds"]) == 1]
    return sum(1 for c in one if c["verdict"] == "rejected"), len(one)


def user_experiment(blocks: list[str], alpha: float, n_seeds: int, seed: int) -> dict:
    cfg = sim.Config(sim.normalise(blocks), alpha)
    rng = random.Random(seed)
    a = attempt("you", cfg, n_seeds, rng, 0)
    a["review"] = review(cfg)
    a["verdict"] = ("verified" if a["review"]["replicates"] else "rejected") if a["claimed"] else "no claim"
    return a
