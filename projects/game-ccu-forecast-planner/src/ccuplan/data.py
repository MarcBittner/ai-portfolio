"""Synthetic concurrent-player (CCU) history and the Friday being planned. Seeded, so every run is identical."""
import math
import random

STEP_MIN = 5
PER_DAY = 24 * 60 // STEP_MIN
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
PLAN_DAY = "Friday"
HISTORY_WEEKS = 3

# Past announced events: what the notice promised is not recorded, only what players actually did (multiplier at peak).
PAST_EVENTS = {"streamer": [2.2, 2.6, 2.4], "tournament": [1.5, 1.7], "sale": [1.3, 1.25], "update": [1.4, 1.6, 1.5]}


def shape(day: int, minute: float) -> float:
    h = minute / 60
    evening = math.exp(-(((h - 20.5 + 12) % 24 - 12) ** 2) / 14)
    lunch = math.exp(-((h - 13) ** 2) / 8)
    weekend = {4: 1.15, 5: 1.3, 6: 1.2}.get(day, 1.0)
    return (2500 + 14000 * evening + 4000 * lunch) * weekend


def day_curve(week: int, day: int) -> list[float]:
    rng = random.Random(1000 * week + day)
    level = 1.0 + 0.04 * week
    noise, out = 0.0, []
    for i in range(PER_DAY):
        noise = 0.85 * noise + rng.gauss(0, 0.012)
        out.append(shape(day, i * STEP_MIN) * level * (1 + noise))
    return out


def history() -> list[tuple[int, int, list[float]]]:
    return [(w, d, day_curve(w, d)) for w in range(HISTORY_WEEKS) for d in range(7)]


def event_factor(minute: float, start: float, duration: float, mult: float, ramp: float = 20) -> float:
    if minute < start or minute > start + duration + 3 * ramp:
        return 1.0
    if minute < start + ramp:
        return 1 + (mult - 1) * (minute - start) / ramp
    if minute <= start + duration:
        return mult
    return 1 + (mult - 1) * max(0.0, 1 - (minute - start - duration) / (3 * ramp))


def actual_day(events: list[dict]) -> list[float]:
    """What really happens on the planned Friday: the forecaster never sees this."""
    base = day_curve(HISTORY_WEEKS, DAYS.index(PLAN_DAY))
    out = []
    for i, v in enumerate(base):
        for e in events:
            v *= event_factor(i * STEP_MIN, e["start_min"], e["duration_min"], e["multiplier"])
        out.append(v)
    return out
