"""Made-up cars and drives. One reading is one drive. Nothing here describes a real vehicle."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

START = datetime(2026, 9, 7)  # a Monday
DAYS = 21
NOW = START + timedelta(days=DAYS, hours=6)  # the Monday morning on which the question is asked
FRIDAY = START + timedelta(days=11)
OLD, NEW = "4.2", "4.3"
MODELS = ("A", "B", "C", "D")
BASE_TEMP = {"A": 24.0, "B": 25.0, "C": 23.0, "D": 26.0}
REGIONS = {"warm": (24.0, 33.0, -99.0), "mild": (17.0, 45.0, -120.0), "cool": (11.0, 53.0, -122.0)}


@dataclass
class Plan:
    """What is really true for one model. The comparison never sees it."""

    cars: int = 600
    share_updated: float = 0.5
    rise_long: float = 0.0  # fast charging on a long drive
    rise_local: float = 0.0  # fast charging near home
    rise_other: float = 0.0  # no fast charging
    rise_very_late_only: float = 0.0  # only on drives that upload after more than three days
    chargers_changed: float = 0.0  # not the software: chargers in the warm region, from the update days on
    warm_first: bool = True


STORY = {
    "A": Plan(),
    "B": Plan(rise_long=5.6, rise_local=0.4),
    "C": Plan(),
    "D": Plan(rise_long=0.9, rise_local=0.6, rise_other=0.3),
}


def _late(rng, long_drive: bool) -> timedelta:
    """How long after the drive its reading arrives."""
    u = rng.random()
    if long_drive:  # beyond the phone network, so the car uploads when it gets back
        if u < 0.18:
            hours = rng.uniform(0.02, 0.6)
        elif u < 0.66:
            hours = rng.uniform(2, 23)
        elif u < 0.93:
            hours = rng.uniform(25, 70)
        else:
            hours = rng.uniform(76, 150)
    else:
        if u < 0.95:
            hours = rng.uniform(0.01, 0.4)
        elif u < 0.99:
            hours = rng.uniform(2, 20)
        else:
            hours = rng.uniform(25, 60)
    return timedelta(seconds=int(hours * 3600))


def fleet(plans: dict[str, Plan], seed: int, never_report: int = 0):
    """Return (readings in order of arrival, the update service's list of cars).

    A reading's "kind" says which trap it is; the pipeline does not get to see that field.
    """
    rng = np.random.default_rng(seed)
    readings, updates = [], []
    silent_left = never_report
    serial = 0
    for model, plan in plans.items():
        for n in range(plan.cars):
            region = ("warm", "mild", "cool")[int(rng.choice(3, p=[0.35, 0.35, 0.30]))]
            mean_air, lat, lon = REGIONS[region]
            vin = f"MADEUP{model}{seed % 1000:03d}{n:07d}"
            own = rng.normal(0, 1.5)
            update_at = None
            chance = plan.share_updated
            if plan.warm_first:
                chance *= {"warm": 1.55, "mild": 0.85, "cool": 0.55}[region]
            if rng.random() < min(chance, 0.95):
                first = {"warm": 7, "mild": 10, "cool": 12}[region] if plan.warm_first else 8
                update_at = START + timedelta(days=int(first + rng.integers(0, 4)), hours=13)
                updates.append({"vin": vin, "model": model, "updated_at": update_at})
            silent = update_at is not None and silent_left > 0 and rng.random() < 0.04
            silent_left -= silent
            clock_ahead = timedelta(minutes=int(rng.integers(1, 5))) if rng.random() < 0.02 else timedelta(0)
            for day in range(DAYS + 1):
                season = 0.22 * day  # the autumn in this made-up year gets warmer
                for _ in range(int(rng.choice(4, p=[0.18, 0.32, 0.32, 0.18]))):
                    long_drive = rng.random() < 0.085
                    fast = rng.random() < (0.85 if long_drive else 0.08)
                    at = START + timedelta(days=day, seconds=int(rng.uniform(5 * 3600, 23.9 * 3600)))
                    if day == DAYS:  # only the hours before the question is asked
                        at = START + timedelta(days=day, seconds=int(rng.uniform(0, 6 * 3600)))
                    new = update_at is not None and at >= update_at
                    if new and silent:
                        continue
                    air = mean_air + season + rng.normal(0, 3.5)
                    late = _late(rng, long_drive)
                    temp = BASE_TEMP[model] + 0.5 * air + own + rng.normal(0, 1.4)
                    if fast:
                        temp += 7.0 + (5.0 if long_drive else 0.0)
                    if new:
                        temp += (plan.rise_long if long_drive else plan.rise_local) if fast else plan.rise_other
                        if late > timedelta(hours=72):
                            temp += plan.rise_very_late_only
                    if plan.chargers_changed and fast and region == "warm" and day >= 8:
                        temp += plan.chargers_changed
                    serial += 1
                    readings.append({
                        "reading_id": f"r{seed:x}-{serial:07d}", "vin": vin, "model": model,
                        "software": NEW if new else OLD, "driven_at": at + clock_ahead,
                        "arrived_at": at + late, "temperature_max": round(float(temp), 1),
                        "air_temperature": round(float(air), 1), "fast_charging": bool(fast),
                        "latitude": round(lat + float(rng.normal(0, 1)), 4),
                        "longitude": round(lon + float(rng.normal(0, 1)), 4), "kind": "drive",
                    })
    _add_traps(rng, readings)
    readings = [r for r in readings if r["arrived_at"] < NOW]
    readings.sort(key=lambda r: (r["arrived_at"], r["reading_id"]))
    return readings, updates


def _add_traps(rng, readings):
    count = len(readings)
    for i in rng.choice(count, size=count // 70, replace=False):  # the same reading sent twice
        copy = dict(readings[i], kind="sent twice")
        hours = rng.uniform(0.05, 1) if rng.random() < 0.8 else rng.uniform(2, 60)
        copy["arrived_at"] = copy["arrived_at"] + timedelta(seconds=int(hours * 3600))
        readings.append(copy)
    for n, i in enumerate(rng.choice(count, size=min(40, count), replace=False)):  # two true drives, equal values
        readings.append(dict(readings[i], reading_id=f"{readings[i]['reading_id']}-b{n}", kind="equal values"))
    for i in rng.choice(count, size=max(3, count // 2000), replace=False):  # a clock years ahead
        readings[i] = dict(readings[i], driven_at=readings[i]["driven_at"] + timedelta(days=3 * 365), kind="wrong clock")
