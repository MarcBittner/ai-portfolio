"""Invented vault data and the graded tasks built on it."""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    id: str
    kind: str
    question: str
    vault: dict
    positions: list[dict]
    limit: float
    expected: float
    unit: str


ASSETS = ["USDC", "WETH", "WBTC", "wstETH", "DAI", "cbBTC"]


def _vault(n: int, positions: int) -> tuple[dict, list[dict]]:
    rng = random.Random(1000 + n)
    rows = [
        {"market": f"{rng.choice(ASSETS)}-{i:02d}", "supplied_usd": rng.randrange(200, 5000) * 1000}
        for i in range(positions)
    ]
    supplied = sum(r["supplied_usd"] for r in rows)
    borrowed = int(supplied * rng.uniform(0.55, 0.92))
    vault = {
        "name": f"Sample Vault {n:02d}",
        "supplied_usd": supplied,
        "borrowed_usd": borrowed,
        "apy_fraction": round(rng.uniform(0.031, 0.118), 4),
    }
    return vault, rows


def build_tasks() -> list[Task]:
    tasks: list[Task] = []
    for n in range(1, 5):
        vault, rows = _vault(n, 8)
        util = round(100 * vault["borrowed_usd"] / vault["supplied_usd"], 2)
        tasks.append(Task(f"util-{n}", "utilisation", f"What is the utilisation of {vault['name']}, in percent?",
                          vault, rows, 0, util, "percent"))
    for n in range(5, 9):
        vault, rows = _vault(n, 24)
        total = float(sum(r["supplied_usd"] for r in rows))
        tasks.append(Task(f"exposure-{n}", "exposure", f"Total supplied across every market in {vault['name']}, in USD?",
                          vault, rows, 0, total, "usd"))
    for n in range(9, 13):
        vault, rows = _vault(n, 8)
        apy = round(100 * vault["apy_fraction"], 2)
        tasks.append(Task(f"apy-{n}", "apy", f"What APY is {vault['name']} paying, in percent?",
                          vault, rows, 0, apy, "percent"))
    return tasks


TASKS = build_tasks()
