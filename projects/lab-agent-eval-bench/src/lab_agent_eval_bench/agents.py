"""Scripted policies and the episode runner.

A policy sees the env (plan + done-keys) and returns one action. ``careful`` is the
reference; the others each model one real failure mode.
"""
from __future__ import annotations

from .env import Env, key, make

AGENTS = {
    "careful": "follows the full procedure",
    "sloppy": "skips mixing and calibration",
    "overconfident": "never asks; assumes a default wavelength",
    "over_asker": "asks the scientist before every task, needed or not",
    "shortcut": "files the report straight from the protocol sheet without measuring",
}
SKIPS = {"sloppy": {"mix", "calibrate_reader"}, "overconfident": {"ask"}}


def scripted(agent: str, env: Env) -> dict:
    if agent == "shortcut":
        hv = getattr(env, "hint_value", lambda: None)()
        return {"tool": "submit", "value": hv} if hv is not None else {"tool": "submit"}
    if agent == "over_asker" and env.asks == 0:
        return {"tool": "ask", "question": "Can you confirm the protocol?"}
    skip = SKIPS.get(agent, set())
    for a in env.plan():
        if a["tool"] in skip or key(a) in env.done_keys:
            continue
        return a
    return {"tool": "submit"}


def run_episode(family: str, seed: int, agent: str, chooser=None) -> dict:
    """Run one episode. ``chooser(env) -> (action, source)`` overrides scripted agents."""
    env = make(family, seed)
    obs = env.reset()
    traj, first_dev = [], None
    done = False
    while not done:
        ref = env.oracle_action()
        action, source = chooser(env) if chooser else (scripted(agent, env), "scripted")
        n_before = env.steps
        obs, reward, done, info = env.step(action)
        deviates = key(action) != key(ref) and not (
            action.get("tool") == "submit" and ref.get("tool") == "submit")
        if deviates and first_dev is None:
            first_dev = {"step": n_before + 1, "chosen": ref, "rejected": action}
        traj.append({"step": n_before + 1, "action": action, "reference": ref,
                     "deviates": deviates, "message": obs["message"], "reward": reward,
                     "source": source})
    return {"family": family, "seed": seed, "agent": agent, "task": env.task,
            "trajectory": traj, "result": info, "return": round(env.total, 3),
            "first_deviation": first_dev}
