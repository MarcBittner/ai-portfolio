"""Synthetic, fictional network terrain: timestamped events per attack path.

A path is scored on day D. Whether it gets exploited depends only on what was true
on day D. Responders react afterwards (alerts spike, credentials get reset), which
is exactly what a careless join leaks back into training."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

HORIZON = 90  # days of history


@dataclass(frozen=True)
class Event:
    path: int
    day: int
    kind: str
    value: float


@dataclass(frozen=True)
class Example:
    path: int
    day: int
    exploited: int


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def build(n: int = 1500, seed: int = 7, first_path: int = 0, cloud_share: float = 0.2):
    rng = random.Random(seed)
    events: list[Event] = []
    examples: list[Example] = []
    for i in range(first_path, first_path + n):
        day = rng.randint(30, HORIZON - 10)
        cloud = rng.random() < cloud_share
        hops = rng.randint(1, 6)
        cvss = round(min(10.0, max(0.0, rng.gauss(7.4 if cloud else 6.0, 1.8))), 1)
        creds = rng.choices([0, 1, 2, 3], [0.35 if cloud else 0.55, 0.3, 0.2, 0.1])[0]
        mfa = round(rng.random(), 2)
        crown = 1 if rng.random() < 0.3 else 0
        old = day - rng.randint(1, 20)
        events += [
            Event(i, old, "hops", hops),
            Event(i, old, "max_cvss", cvss),
            Event(i, day - rng.randint(0, 2), "exposed_creds", creds),
            Event(i, old, "mfa_coverage", mfa),
            Event(i, old, "crown_jewel", crown),
            Event(i, day - rng.randint(0, 6), "alerts", rng.randint(0, 4)),
        ]
        z = 0.55 * (cvss - 6) + 1.1 * creds - 2.2 * mfa - 0.45 * (hops - 3) + 0.4 * crown - 0.4
        hit = 1 if rng.random() < _sigmoid(1.3 * z) else 0
        examples.append(Example(i, day, hit))
        if hit:
            after = day + rng.randint(1, 8)
            events.append(Event(i, after, "alerts", rng.randint(6, 15)))
            events.append(Event(i, after, "exposed_creds", 0))
        elif rng.random() < 0.3:
            events.append(Event(i, day + rng.randint(1, 8), "alerts", rng.randint(0, 4)))
    return events, examples
