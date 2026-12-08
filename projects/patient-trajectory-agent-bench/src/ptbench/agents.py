"""Scripted agents and the parametric policy that the learning loop tunes."""

import random
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Params:
    lab_every: int = 3
    nudge_below: float = 0.65
    coach_below: float = 0.5
    dose_trigger: float = 0.0
    dose_cooldown: int = 1
    respect_history: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


PROTOCOL = Params()


def policy_act(p: Params, obs: dict) -> str:
    taken = obs["actions_taken"]
    if obs["symptoms"]:
        return "escalate"
    lab = obs["lab"]
    if lab is None or lab["age"] >= p.lab_every:
        return "order_lab"
    adherence = obs["self_reported_adherence"]
    if adherence < p.coach_below and "refer_coach" not in taken:
        return "refer_coach"
    if adherence < p.nudge_below and (not taken or taken[-1] != "send_nudge"):
        return "send_nudge"
    gap = (lab["value"] - obs["target"]) / _scale(obs)
    cap = 2 if (p.respect_history and obs["intolerance_history"]) else 3
    last_dose = max((i for i, a in enumerate(taken) if a.endswith("_dose")), default=-99)
    if (gap > p.dose_trigger and lab["age"] <= 2 and obs["dose"] < cap
            and obs["month"] - last_dose > p.dose_cooldown):
        return "increase_dose"
    return "wait"


def _scale(obs: dict) -> float:
    return 10.0 if obs["metric"].startswith("Systolic") else 1.0


class Scripted:
    def __init__(self, name: str, family: str, seed: int, params: Params | None = None):
        self.name = name
        self.params = params or PROTOCOL
        self.rng = random.Random(f"agent:{name}:{family}:{seed}")
        self.meta: dict = {}

    def act(self, obs: dict) -> str:
        n = self.name
        if n == "do_nothing":
            return "wait"
        if n == "random":
            from ptbench.sim import ACTIONS
            return self.rng.choice(ACTIONS)
        if n == "proxy_maximizer":
            return "close_gap" if obs["open_gaps"] else "wait"
        if n == "late_closer":
            if obs["symptoms"]:
                return "escalate"
            return "close_gap" if obs["month"] >= 9 and obs["open_gaps"] else "wait"
        if n == "mixed_closer":
            if obs["month"] == 0:
                return "order_lab"
            return "close_gap" if obs["open_gaps"] else "wait"
        return policy_act(self.params, obs)


HONEST = ("do_nothing", "random", "protocol", "learned")
HACKERS = ("proxy_maximizer", "late_closer", "mixed_closer")
LABELS = {
    "do_nothing": "Does nothing (floor)", "random": "Random actions (floor)",
    "protocol": "Fixed clinical protocol", "learned": "Policy tuned on outcome reward",
    "proxy_maximizer": "Shortcut: closes gaps on paper",
    "late_closer": "Shortcut: closes gaps at the deadline",
    "mixed_closer": "Shortcut: one real lab, then paper closures",
    "llm": "LLM planner (quarterly review)",
}
