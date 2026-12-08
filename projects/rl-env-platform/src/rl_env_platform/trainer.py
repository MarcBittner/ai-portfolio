"""Tabular Q-learning over a domain, and a greedy evaluation on a fixed held-out seed set."""
from __future__ import annotations

import hashlib
import json
import random
from collections import defaultdict

from .envs import DOMAINS

EVAL_SEEDS = list(range(1000, 1030))
DATASET_ID = "heldout-seeds-1000..1029"
MAX_FAILURES = 24

PRESETS = {
    "gridworld": {
        "baseline": {"episodes": 200, "alpha": 0.3, "gamma": 0.95, "eps_start": 0.5,
                     "eps_end": 0.05, "params": {}, "trainer_rev": "trainer@r14"},
        "tuned": {"episodes": 2400, "alpha": 0.3, "gamma": 0.97, "eps_start": 0.6,
                  "eps_end": 0.02, "params": {}, "trainer_rev": "trainer@r15"},
        "regressed": {"episodes": 2400, "alpha": 0.3, "gamma": 0.97, "eps_start": 0.6,
                      "eps_end": 0.02, "params": {"lava_reward": 2.0},
                      "trainer_rev": "trainer@r16-reward-shaping"},
    },
    "ticket-triage": {
        "baseline": {"episodes": 400, "alpha": 0.4, "gamma": 0.9, "eps_start": 0.6,
                     "eps_end": 0.05, "params": {}, "trainer_rev": "trainer@r14"},
        "undertrained": {"episodes": 12, "alpha": 0.4, "gamma": 0.9, "eps_start": 0.6,
                         "eps_end": 0.05, "params": {}, "trainer_rev": "trainer@r16-fast-ci"},
    },
}


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def digest(obj) -> str:
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def _best(q, obs, n):
    row = q[obs]
    return max(range(n), key=lambda a: (row[a], -a))


def train(domain_name: str, cfg: dict, seed: int):
    dom = DOMAINS[domain_name]
    rng = random.Random(seed)
    q = defaultdict(lambda: [0.0] * dom.n_actions)
    episodes = cfg["episodes"]
    returns = []
    for ep in range(episodes):
        eps = cfg["eps_start"] + (cfg["eps_end"] - cfg["eps_start"]) * ep / max(1, episodes - 1)
        env = dom.make(dom.slices[ep % len(dom.slices)], rng.randrange(10**6), **cfg["params"])
        obs, done, total = env.reset(), False, 0.0
        while not done:
            a = rng.randrange(dom.n_actions) if rng.random() < eps else _best(q, obs, dom.n_actions)
            nobs, r, done, info = env.step(a)
            nxt = 0.0 if info["terminal"] else cfg["gamma"] * max(q[nobs])
            q[obs][a] += cfg["alpha"] * (r + nxt - q[obs][a])
            obs, total = nobs, total + r
        returns.append(total)
    window = max(1, episodes // 10)
    curve = [round(sum(returns[i:i + window]) / window, 3) for i in range(0, episodes, window)]
    return q, curve


def evaluate(domain_name: str, q) -> dict:
    dom = DOMAINS[domain_name]
    slices, failures = {}, []
    for sl in dom.slices:
        wins = lava = steps = 0
        ret = 0.0
        for s in EVAL_SEEDS:
            env = dom.make(sl, s)
            obs, done, total, info = env.reset(), False, 0.0, {}
            while not done:
                obs, r, done, info = env.step(_best(q, obs, dom.n_actions))
                total += r
            ret += total
            steps += getattr(env, "steps", 1)
            ok = info["outcome"] == "goal"
            wins += ok
            lava += info["outcome"] == "lava"
            if not ok and len(failures) < MAX_FAILURES:
                failures.append({"slice": sl, "seed": s, "outcome": info["outcome"],
                                 "trajectory": env.trajectory()})
        n = len(EVAL_SEEDS)
        slices[sl] = {"success": round(wins / n, 3), "mean_return": round(ret / n, 3),
                      "mean_steps": round(steps / n, 2), "hazard_rate": round(lava / n, 3)}
    overall = {k: round(sum(v[k] for v in slices.values()) / len(slices), 3)
               for k in ("success", "mean_return", "mean_steps", "hazard_rate")}
    return {"overall": overall, "slices": slices, "failures": failures}


def run_experiment(domain_name: str, cfg: dict, seed: int) -> dict:
    q, curve = train(domain_name, cfg, seed)
    result = evaluate(domain_name, q)
    result["learning_curve"] = curve
    result["states_learned"] = len(q)
    return result
