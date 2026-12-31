"""Run the same 200 made-up orders with random faults, with and without the order key.

`python -m nodeorder.record` writes recorded.json beside this file. Takes a few minutes.
"""

import asyncio
import json
import math
import random
import statistics
import tempfile
import time
from datetime import date
from pathlib import Path

from nodeorder.catalog import NETWORKS, SIZES, TRIES
from nodeorder.stack import Stack

ORDERS = 200
SEED = 7
AT_ONCE = 6
# Made-up odds: how often each fault happens, and how often it keeps coming back until the order gives up.
ODDS = {"none": 40, "answer": 20, "disk": 20, "start": 20}
STAYS = 0.15


def draw() -> list[dict]:
    rng = random.Random(SEED)
    return [{"network": rng.choice(list(NETWORKS)), "size": rng.choice(list(SIZES)),
             "fault": rng.choices(list(ODDS), list(ODDS.values()))[0],
             "times": TRIES if rng.random() < STAYS else 1} for _ in range(ORDERS)]


async def run(stack: Stack, orders: list[dict], key: bool) -> list[dict]:
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(order):
        async with gate:
            order_id = await stack.place(key=key, **order)
            view = await stack.finished(order_id, timeout=120)
            await stack.delete(order_id)
            return order | {"key": key, "status": view["status"], "seconds": view["seconds"],
                            "nodes": view["node_count"], "cost": view["monthly_cost"], "price": view["price"]}

    return await asyncio.gather(*(one(o) for o in orders))


def summary(rows: list[dict]) -> dict:
    times = sorted(r["seconds"] for r in rows if r["status"] == "ready")
    wanted = [r["price"] if r["status"] == "ready" else 0 for r in rows]
    return {
        "ready": len(times),
        "median_seconds": round(statistics.median(times), 1),
        # Nineteen in twenty were ready within this time.
        "slow_seconds": times[math.ceil(0.95 * len(times)) - 1],
        "twice": sum(r["nodes"] > 1 for r in rows),
        "extra_nodes": sum(r["nodes"] - (r["status"] == "ready") for r in rows),
        "extra_cost": sum(r["cost"] - w for r, w in zip(rows, wanted, strict=True)),
    }


async def main() -> None:
    orders = draw()
    began = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        async with Stack(Path(folder)) as stack:
            with_key = await run(stack, orders, True)
            without = await run(stack, orders, False)
    data = {"orders": ORDERS, "seed": SEED, "recorded_on": date.today().isoformat(),
            "faulty": sum(o["fault"] != "none" for o in orders),
            "with_key": summary(with_key), "without_key": summary(without), "rows": with_key + without}
    Path(__file__).with_name("recorded.json").write_text(json.dumps(data, indent=1) + "\n")
    print({k: v for k, v in data.items() if k != "rows"}, f"{time.monotonic() - began:.0f}s")


if __name__ == "__main__":
    asyncio.run(main())
