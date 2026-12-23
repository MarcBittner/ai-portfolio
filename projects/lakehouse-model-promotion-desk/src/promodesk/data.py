"""Invented parcel history. A new hub opens in week 11, which the first model has never seen."""

import math
import random
import sqlite3
from pathlib import Path

REGIONS = ("Metro", "Coast", "Valley", "Uplands")
TRAINED_THROUGH = 8
HUB_OPENS = 11
LAST_WEEK = 18
PER_WEEK = 700


def rows(seed: int = 7):
    rng = random.Random(seed)
    parcel = 0
    for week in range(1, LAST_WEEK + 1):
        for _ in range(PER_WEEK):
            parcel += 1
            region = rng.choice(REGIONS)
            new_hub = week >= HUB_OPENS and rng.random() < min(0.6, 0.25 + 0.07 * (week - HUB_OPENS))
            distance = max(2.0, rng.gauss(95 if new_hub else 38, 18 if new_hub else 14))
            stops = rng.randint(1, 40)
            load = min(1.0, max(0.2, rng.gauss(0.70, 0.12)))
            if new_hub:
                # Out of the new hub, long runs go by trunk road and arrive on time more often than short ones.
                score = 0.4 - 0.055 * (distance - 95) + 0.09 * (stops - 20) + 2.0 * (load - 0.7)
            else:
                score = -1.9 + 0.055 * (distance - 38) + 0.085 * (stops - 20) + 4.5 * (load - 0.7)
            score += 0.5 if region == "Uplands" else 0.0
            late = int(rng.random() < 1 / (1 + math.exp(-score)))
            scan_delay = rng.gauss(34 if late else 6, 9)
            yield (parcel, week, region, "North Cross" if new_hub else "Old Town",
                   round(distance, 1), stops, round(load, 3), round(scan_delay, 1), late)


def build(path: Path) -> None:
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE parcels (parcel_id INTEGER PRIMARY KEY, week INT, region TEXT, hub TEXT,"
            " distance_km REAL, stops_before INT, load_factor REAL, scan_delay_min REAL, late INT)"
        )
        db.executemany("INSERT INTO parcels VALUES (?,?,?,?,?,?,?,?,?)", rows())
        db.executescript(SQL)


SQL = (Path(__file__).parent / "features.sql").read_text()
