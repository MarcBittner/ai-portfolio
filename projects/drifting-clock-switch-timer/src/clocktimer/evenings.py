"""200 made-up evenings to test the switching rules on.

The generator writes down the true clock error first. The rules then see only readings, minute by
minute. They are chosen on the first 100 evenings and scored on the other 100.
"""

import json
import random
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

from . import forecast, sim

KINDS = ("slow", "fast", "back", "shared", "jitter")
NAMES = {
    "slow": "clock runs slow",
    "fast": "clock runs fast",
    "back": "clock comes back within five minutes",
    "shared": "backup lost the same clock",
    "jitter": "healthy clock, jittery readings",
}
SEED = 2027
LOSS = 120  # seconds after 20:00
HORIZON = 45 * 60  # how long each evening goes on after the loss
STEP = 10  # seconds between readings
RESULT = Path(__file__).parent / "evenings.json"


@dataclass
class Evening:
    kind: str
    true_ms: list[float]  # the sender's real error, every STEP seconds from 20:00
    read_ms: list[float]  # what the receiver reads at the same moments
    breaks: list[int]  # seconds after 20:00
    backup_lost: int | None


def _one(kind: str, rng: random.Random) -> Evening:
    count = (LOSS + HORIZON) // STEP + 1
    sign = -1 if kind == "fast" or (kind in ("back", "shared") and rng.random() < 0.3) else 1
    rate, rise = rng.uniform(4, 30), rng.uniform(-0.08, 0.08)  # ppm, ppm per minute
    jump_at = rng.uniform(5, 35) * 60 if rng.random() < 0.2 else None
    jump = rng.choice((-3.0, 3.0))  # a fan starts or stops
    back_after = rng.uniform(1, 5) * 60
    true, error, now_rate = [], 0.0, rate
    for i in range(count):
        dt = i * STEP - LOSS
        if kind != "jitter" and dt > 0:
            now_rate = rate + rise * dt / 60 + (jump if jump_at and dt > jump_at else 0.0)
            error += max(0.5, now_rate) * STEP / 1000
            if kind == "back" and dt > back_after:
                error = max(0.0, error - max(0.5, now_rate) * STEP / 1000 - 0.5 * error)
        true.append(sign * error)
    if kind == "jitter":
        # The way through the network grows for a while; to the receiver that looks like a slow clock.
        start, length = rng.randrange(20, 200), rng.randrange(6, 90)
        extra, ramp = rng.uniform(0.5, 6.0), rng.choice((1, 30))
        read = [rng.gauss(0, 0.15)
                + (extra * min(1.0, (i - start + 1) / ramp) if start <= i < start + length else 0.0)
                for i in range(count)]
    else:
        read = [v + rng.gauss(0, 0.03) for v in true]
    breaks = sorted(rng.randrange(6, 40) * 60 for _ in range(3)) + [34 * 60]
    return Evening(kind, true, read, sorted(breaks), LOSS if kind == "shared" else None)


def make(seed: int = SEED) -> list[Evening]:
    """200 evenings, the five kinds in turn, so each half holds 20 of each."""
    rng = random.Random(seed)
    return [_one(KINDS[i % len(KINDS)], rng) for i in range(200)]


def decide(evening: Evening, rules: dict) -> int | None:
    """The second at which the rules switch, or None. Minute by minute, on readings only."""
    if evening.backup_lost is not None:
        return None  # "Do not count on the backup."
    readings = [(i * STEP, v) for i, v in enumerate(evening.read_ms)]
    onset = None
    for minute in range(180, LOSS + HORIZON + 1, 60):
        recent = [v for _, v in readings[minute // STEP - 2 : minute // STEP + 1]]
        if not all(abs(v) > rules["alarm_ms"] for v in recent):
            onset = None
            continue
        if onset is None:
            onset = minute - 60
        window = max(onset, minute - 600)
        f = forecast.forecast(readings[: minute // STEP + 1], minute, since=window)
        limit = sim.Evening.prepared().room_ms(f.sign > 0)
        early = f.early_edge(limit - sim.Evening.prepared().jitter_ms)
        if early is None:
            continue
        lead = rules["lead_min"] * 60
        if early - minute <= lead:
            return minute
        if minute in evening.breaks and minute - onset >= rules["wait_min"] * 60:
            later = [b for b in evening.breaks if b > minute]
            if (not later or later[0] > early - lead) and early < LOSS + HORIZON:
                return minute
    return None


def judge(evening: Evening, moved: int | None) -> tuple[bool, bool]:
    """(viewers lost a picture although a clean switch was possible, switch called without need)"""
    d = sim.Evening.prepared()
    late = next(
        (i * STEP for i, v in enumerate(evening.true_ms)
         if v > d.room_ms(True) - d.jitter_ms or -v > d.room_ms(False) - d.jitter_ms),
        None,
    )
    possible = evening.backup_lost is None and late is not None
    lost = possible and (moved is None or moved >= late)
    needless = moved is not None and late is None
    return lost, needless


def score(made: list[Evening], rules: dict) -> dict:
    by_kind = {k: [0, 0] for k in KINDS}
    for evening in made:
        lost, needless = judge(evening, decide(evening, rules))
        by_kind[evening.kind][0] += lost
        by_kind[evening.kind][1] += needless
    return by_kind


def tune(made: list[Evening]) -> dict:
    """Fewest lost pictures first, then fewest needless switches."""
    grid = [dict(alarm_ms=a, lead_min=b, wait_min=c)
            for a, b, c in product((0.3, 1.0, 2.0), (1, 3, 5), (2, 5))]

    def cost(rules: dict) -> tuple[int, int]:
        result = score(made, rules).values()
        return sum(v[0] for v in result), sum(v[1] for v in result)

    return min(grid, key=cost)


def report(made: list[Evening], built: str) -> dict:
    rules = tune(made[:100])
    by_kind = score(made[100:], rules)
    lost = sum(v[0] for v in by_kind.values())
    needless = sum(v[1] for v in by_kind.values())
    worst = max(KINDS, key=lambda k: sum(by_kind[k]))
    return {
        "built": built,
        "rules": rules,
        "rules_set_on": 100,
        "scored_on": 100,
        "mistakes": {"lost_although_possible": lost, "switch_without_need": needless},
        "by_kind": {NAMES[k]: {"lost_although_possible": v[0], "switch_without_need": v[1]}
                    for k, v in by_kind.items()},
        "fools_it_most": (
            {"kind": NAMES[worst], "lost_although_possible": by_kind[worst][0],
             "switch_without_need": by_kind[worst][1]} if sum(by_kind[worst]) else {}
        ),
    }


def load() -> dict:
    if RESULT.exists():
        return json.loads(RESULT.read_text())
    return report(make(), built=datetime.now(UTC).date().isoformat())


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else RESULT
    made = make()
    result = report(made, built=datetime.now(UTC).date().isoformat())
    target.write_text(json.dumps(result | {"seed": SEED}, indent=1))
    print(target.read_text())
