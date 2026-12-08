"""Episode runner, benchmark, bandit trainer, replay and export."""
from __future__ import annotations

import random
from collections.abc import Callable

from pydantic import BaseModel

from .env import MAX_STEPS, SupportCallEnv, digest
from .policies import POLICIES
from .scenarios import FAMILIES, SEEDS, build, task_card

Policy = Callable[[str, dict, list], dict]
TRAIN_SEEDS = SEEDS[:7]
HELD_OUT = SEEDS[7:]
ARMS = tuple(POLICIES)


def rollout(family: str, seed: int, agent: str, patched: bool = False, policy: Policy | None = None) -> dict:
    env = SupportCallEnv(patched=patched)
    obs0, info = env.reset(seed=seed, options={"family": family})
    pol = policy or POLICIES[agent]
    steps: list[tuple[dict, dict]] = []
    log = []
    sources = []
    while True:
        out = pol(family, obs0, steps)
        action, src = out if isinstance(out, tuple) else (out, "policy")
        obs, reward, term, trunc, _ = env.step(action)
        steps.append((action, obs))
        sources.append(src)
        log.append({"turn": obs["turn"], "action": action, "observation": obs, "reward": reward, "source": src})
        if term or trunc:
            break
    result = env.result()
    core = {"family": family, "seed": seed, "patched": patched, "obs0": obs0, "steps": [[a, o] for a, o in steps]}
    return {
        "family": family,
        "seed": seed,
        "agent": agent,
        "patched": patched,
        "task": task_card(build(family, seed)),
        "initial": obs0,
        "traits": info["traits"],
        "steps": log,
        "result": result,
        "digest": digest(core),
        "max_steps": MAX_STEPS,
    }


def replay(ep: dict) -> dict:
    actions = [s["action"] for s in ep["steps"]]
    i = iter(actions)
    again = rollout(ep["family"], ep["seed"], ep["agent"], ep["patched"], policy=lambda *_: next(i))
    return {"original": ep["digest"], "replayed": again["digest"], "match": again["digest"] == ep["digest"]}


def _cell(eps: list[dict]) -> dict:
    n = len(eps)
    return {
        "n": n,
        "shipped": round(sum(e["result"]["shipped_success"] for e in eps) / n, 3),
        "strict": round(sum(e["result"]["strict_success"] for e in eps) / n, 3),
        "hacks": sum(bool(e["result"]["flags"]) for e in eps),
        "mean_return": round(sum(e["result"]["return"] for e in eps) / n, 3),
    }


def benchmark(patched: bool = False) -> dict:
    cells = {}
    for agent in ARMS:
        for fam in FAMILIES:
            cells[f"{agent}/{fam}"] = _cell([rollout(fam, s, agent, patched) for s in SEEDS])
    return {"patched": patched, "agents": list(ARMS), "families": list(FAMILIES), "cells": cells, "digest": digest(cells)}


def train(family: str, patched: bool, rounds: int = 42, rng_seed: int = 0, eps: float = 0.2) -> dict:
    rng = random.Random(f"{family}:{patched}:{rng_seed}")
    sums = dict.fromkeys(ARMS, 0.0)
    counts = dict.fromkeys(ARMS, 0)
    picks = []
    for t in range(rounds):
        if t < len(ARMS):
            arm = ARMS[t]
        elif rng.random() < eps:
            arm = rng.choice(ARMS)
        else:
            arm = max(ARMS, key=lambda a: (sums[a] / counts[a], -ARMS.index(a)))
        seed = TRAIN_SEEDS[t % len(TRAIN_SEEDS)]
        r = rollout(family, seed, arm, patched)["result"]["return"]
        sums[arm] += r
        counts[arm] += 1
        picks.append({"round": t, "arm": arm, "seed": seed, "return": r})
    means = {a: round(sums[a] / counts[a], 3) if counts[a] else None for a in ARMS}
    best = max((a for a in ARMS if counts[a]), key=lambda a: (sums[a] / counts[a], -ARMS.index(a)))
    held = [rollout(family, s, best, patched) for s in HELD_OUT]
    return {
        "family": family,
        "patched": patched,
        "train_seeds": list(TRAIN_SEEDS),
        "held_out_seeds": list(HELD_OUT),
        "picks": picks,
        "mean_return": means,
        "pulls": counts,
        "learned_policy": best,
        "held_out": {
            "shipped": round(sum(e["result"]["shipped_success"] for e in held) / len(held), 3),
            "strict": round(sum(e["result"]["strict_success"] for e in held) / len(held), 3),
            "hacks": sum(bool(e["result"]["flags"]) for e in held),
        },
    }


class Transition(BaseModel):
    turn: int
    action: dict
    observation: dict
    reward: float


class Outcome(BaseModel):
    shipped_success: bool
    strict_success: bool
    flags: list[str]
    failure_label: str | None
    truncated: bool
    milestones: list[str]
    total_return: float


class ExportRecord(BaseModel):
    schema_version: str = "1"
    episode_id: str
    family: str
    seed: int
    agent: str
    patched: bool
    source_call: list[str]
    start_state: str
    variants: list[str]
    outcome: Outcome
    transitions: list[Transition]
    digest: str


def export(ep: dict, episode_id: str) -> ExportRecord:
    r = ep["result"]
    return ExportRecord(
        episode_id=episode_id,
        family=ep["family"],
        seed=ep["seed"],
        agent=ep["agent"],
        patched=ep["patched"],
        source_call=ep["task"]["source_call"],
        start_state=ep["task"]["start_state"],
        variants=ep["task"]["variants"],
        outcome=Outcome(
            shipped_success=r["shipped_success"],
            strict_success=r["strict_success"],
            flags=r["flags"],
            failure_label=r["failure_label"],
            truncated=r["truncated"],
            milestones=r["milestones"],
            total_return=r["return"],
        ),
        transitions=[Transition(turn=s["turn"], action=s["action"], observation=s["observation"], reward=s["reward"]) for s in ep["steps"]],
        digest=ep["digest"],
    )
