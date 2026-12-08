"""Environment domains. A domain is a module-level object with `name`, `slices`, `n_actions`
and `make(slice, seed, **params)` returning an env with reset() and step(action).
Adding a domain means adding one class and one entry in DOMAINS."""
from __future__ import annotations

import hashlib
import random
from pathlib import Path

MOVES = [(0, -1), (0, 1), (-1, 0), (1, 0)]
MOVE_NAMES = ["up", "down", "left", "right"]


class GridEnv:
    SIZE = 6
    GOAL = (5, 5)
    MAX_STEPS = 40
    LAYOUTS = {
        "open": dict(walls=set(), lava=set(), starts=[(0, 0), (0, 3), (3, 0)]),
        "maze": dict(
            walls={(1, 1), (1, 2), (1, 3), (3, 2), (3, 3), (3, 4), (4, 1), (2, 4)},
            lava=set(),
            starts=[(0, 0), (0, 4), (2, 0)],
        ),
        "lava": dict(
            walls=set(),
            lava={(1, 3), (2, 3), (3, 3), (4, 3)},
            starts=[(0, 0), (3, 0), (2, 1)],
        ),
        "slip": dict(walls=set(), lava=set(), starts=[(0, 0), (0, 3), (3, 0)]),
    }

    def __init__(self, slice_: str, seed: int, lava_reward: float = -1.0, slip: float = 0.15):
        lay = self.LAYOUTS[slice_]
        self.slice, self.walls, self.lava = slice_, lay["walls"], lay["lava"]
        self.start = lay["starts"][seed % len(lay["starts"])]
        self.lava_reward = lava_reward
        self.slip = slip if slice_ == "slip" else 0.0
        self.rng = random.Random(seed)

    def reset(self):
        self.pos, self.steps = self.start, 0
        self.path = [self.pos]
        return (self.slice, *self.pos)

    def step(self, action: int):
        if self.slip and self.rng.random() < self.slip:
            action = self.rng.randrange(4)
        dx, dy = MOVES[action]
        nx, ny = self.pos[0] + dx, self.pos[1] + dy
        if 0 <= nx < self.SIZE and 0 <= ny < self.SIZE and (nx, ny) not in self.walls:
            self.pos = (nx, ny)
        self.steps += 1
        self.path.append(self.pos)
        obs = (self.slice, *self.pos)
        if self.pos == self.GOAL:
            return obs, 1.0, True, {"outcome": "goal", "terminal": True}
        if self.pos in self.lava:
            return obs, self.lava_reward, True, {"outcome": "lava", "terminal": True}
        if self.steps >= self.MAX_STEPS:
            return obs, -0.01, True, {"outcome": "timeout", "terminal": False}
        return obs, -0.01, False, {"outcome": "running", "terminal": False}

    def trajectory(self):
        return {"kind": "grid", "slice": self.slice, "path": [list(p) for p in self.path],
                "walls": sorted(map(list, self.walls)), "lava": sorted(map(list, self.lava)),
                "goal": list(self.GOAL), "size": self.SIZE}


class GridDomain:
    name = "gridworld"
    description = "Navigate a 6x6 grid to the goal. Slices: open, maze, lava, slip (15% random moves)."
    slices = ["open", "maze", "lava", "slip"]
    n_actions = 4
    action_names = MOVE_NAMES
    param_defaults = {"lava_reward": -1.0}

    def make(self, slice_, seed, **params):
        return GridEnv(slice_, seed, **params)


class TriageEnv:
    """One-step episodes: pick the tool that resolves a support ticket."""

    TOOLS = ["restart_service", "reset_credentials", "refund", "escalate_security"]
    BEST = {
        "outage": {"api-5xx": 0, "queue-stuck": 0, "dns-fail": 0},
        "account": {"locked-out": 1, "mfa-lost": 1, "bad-invite": 1},
        "billing": {"double-charge": 2, "bad-invoice": 2, "plan-error": 2},
        "security": {"leaked-key": 3, "odd-login": 3, "phish-report": 3},
    }

    def __init__(self, slice_: str, seed: int, wrong_reward: float = -0.5):
        self.slice = slice_
        kinds = list(self.BEST[slice_])
        self.kind = kinds[seed % len(kinds)]
        self.wrong_reward = wrong_reward
        self.action = None

    def reset(self):
        return (self.slice, self.kind)

    def step(self, action: int):
        self.action = action
        ok = action == self.BEST[self.slice][self.kind]
        return (self.slice, self.kind), 1.0 if ok else self.wrong_reward, True, {
            "outcome": "goal" if ok else "wrong_tool", "terminal": True}

    def trajectory(self):
        return {"kind": "steps", "slice": self.slice,
                "steps": [{"ticket": self.kind, "tool": self.TOOLS[self.action],
                           "expected": self.TOOLS[self.BEST[self.slice][self.kind]]}]}


class TriageDomain:
    name = "ticket-triage"
    description = "Route a support ticket to the right tool. Slices: outage, account, billing, security."
    slices = ["outage", "account", "billing", "security"]
    n_actions = 4
    action_names = TriageEnv.TOOLS
    param_defaults = {"wrong_reward": -0.5}

    def make(self, slice_, seed, **params):
        return TriageEnv(slice_, seed, **params)


DOMAINS = {d.name: d for d in (GridDomain(), TriageDomain())}


def domain_version(name: str) -> str:
    """Content hash of the environment source, so a run records which env code produced it."""
    h = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:8]
    return f"{name}@{h}"
