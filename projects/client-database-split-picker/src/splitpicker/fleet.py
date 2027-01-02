"""200 made-up platforms from a fixed seed, to see how often the rule of thumb holds under these prices.

The ranges below were written after the rules and were not adjusted to the result.
"""

import json
import random
from pathlib import Path

from splitpicker import generate, plan, usage

SEED = 2027
COUNT = 200
OUT = Path(__file__).parent / "data" / "fleet_count.json"


def profiles(rng):
    out = []
    for i in range(8):
        zone = rng.choice([-5, -6, -7, -8])
        evening = rng.random() < 0.2
        peak = (rng.randint(18, 21) if evening else rng.randint(8, 11)) + (-5 - zone)
        heavy = rng.random() < 0.15
        out.append((f"c{i}", zone, peak % 24, rng.uniform(2, 5), rng.uniform(0.1, 0.8), rng.uniform(0.5, 4),
                    rng.randint(100, 2000), rng.randint(5, 40),
                    rng.uniform(8, 20) if heavy else rng.uniform(0.2, 3), rng.uniform(0.05, 0.5),
                    rng.randint(0, 4) if heavy else None))
    return out


def platform(seed):
    rng = random.Random(seed)
    rows = profiles(rng)
    use = generate.true_use(rows, seed)
    server = [sum(values) for values in zip(*(u["cpu"] for u in use.values()), strict=True)]
    clients = [{"slug": r[0], "name": r[0], "stored_gb": r[6], "memory_gib": r[7]} for r in rows]
    return usage.Platform(clients, use, server, set(), generate.NOBODY, generate.NOBODY_MEMORY_GIB,
                          generate.SHARED_DATA_GB)


def count():
    out = {"platforms": COUNT, "seed": SEED, "largest_alone_lowers_the_bill": 0, "best_is_nobody": 0,
           "own_database_each_is_dearest_of_three": 0}
    for n in range(COUNT):
        planner = plan.Planner(platform(SEED * 1000 + n))
        today = planner.today.total
        largest = planner.split({planner.largest()}).total
        everyone = planner.split(planner.slugs).total
        out["largest_alone_lowers_the_bill"] += largest < today
        out["best_is_nobody"] += not planner.best().moved
        out["own_database_each_is_dearest_of_three"] += everyone > max(today, largest)
    return out


if __name__ == "__main__":
    OUT.write_text(json.dumps(count(), indent=1) + "\n")
    print(OUT.read_text())
