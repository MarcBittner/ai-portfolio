"""Makes the invented week: ordinary noise from a fixed seed, with the five attacks mixed in."""

import random
from collections import defaultdict
from functools import lru_cache

from .attacks import ATTACKS
from .engine import Signal
from .rules import RULES

SEED = 2028
NOISE_PER_DAY = 300
SHARE = 8, 0.8
# Machines and people that trip the same two rules day after day: (how many, rule, rule).
HABITS = (
    (4, "powershell", "wrong_passwords"),
    (3, "powershell", "remote_desktop"),
    (2, "new_place", "wrong_passwords"),
    (2, "new_place", "cloud_upload"),
)
SHARE = 0.75

PEOPLE = [f"{team} person {n:02}" for team in ("Finance", "Sales", "Engineering", "Support", "Legal")
          for n in range(1, 31)]
COMPUTERS = (
    [f"Sales laptop {n:02}" for n in range(1, 21)]
    + [f"Build server {n}" for n in range(1, 13)]
    + [f"File server {n}" for n in range(1, 9)]
    + [f"Admin server {n}" for n in range(1, 7)]
    + [f"Backup server {n}" for n in range(1, 5)]
)
ENTITIES = PEOPLE + COMPUTERS


@lru_cache(maxsize=1)
def make_week() -> tuple[tuple[Signal, ...], dict[str, frozenset[int]]]:
    """Returns the signals and, kept apart from them, which signal ids belong to which attack."""
    rng = random.Random(SEED)
    targets = {a.target for a in ATTACKS}
    quiet = [e for e in ENTITIES if e not in targets]
    pairs = [(a, b) for count, a, b in HABITS for _ in range(count)]
    habitual: dict[str, list[str]] = defaultdict(list)
    for entity, pair in zip(rng.sample(quiet, len(pairs)), pairs, strict=True):
        for rule in pair:
            habitual[rule].append(entity)
    keys = list(RULES)
    weights = [RULES[k].weight for k in keys]
    rows: list[tuple[int, int, str, str, str | None]] = []
    for day in range(1, 8):
        for rule in rng.choices(keys, weights, k=NOISE_PER_DAY):
            if rule in habitual and rng.random() < SHARE:
                entity = rng.choice(habitual[rule])
            else:
                entity = rng.choice(ENTITIES)
            minute = rng.randrange(1440) if rng.random() < 0.3 else rng.randrange(8 * 60, 19 * 60)
            rows.append((day, minute, entity, rule, None))
    for attack in ATTACKS:
        for day, clock, rule in attack.steps:
            hours, minutes = clock.split(":")
            rows.append((day, int(hours) * 60 + int(minutes), attack.target, rule, attack.key))
    rows.sort(key=lambda r: r[:4])
    signals = tuple(Signal(n, day, minute, entity, rule) for n, (day, minute, entity, rule, _) in enumerate(rows, 1))
    truth = {a.key: frozenset(n for n, row in enumerate(rows, 1) if row[4] == a.key) for a in ATTACKS}
    return signals, truth
