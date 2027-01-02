"""Draws the 200 made days before any detector exists. Writes data/days_key.json."""

import json
from pathlib import Path

from world import KINDS, rng

DATA = Path(__file__).parents[1] / "src" / "swapalarm" / "data"


def key():
    r = rng("key", 2026)
    days = []
    for part in ("set", "put_away"):
        for good in (True, False):
            for n in range(50):
                drop = None if good else [r.choice(KINDS), r.choice([0.10, 0.15, 0.20, 0.25, 0.30]), r.randint(2, 14)]
                days.append({"id": f"{part}-{'good' if good else 'drop'}-{n}", "part": part, "drop": drop})
    return days


if __name__ == "__main__":
    (DATA / "days_key.json").write_text(json.dumps(key(), indent=0) + "\n")
