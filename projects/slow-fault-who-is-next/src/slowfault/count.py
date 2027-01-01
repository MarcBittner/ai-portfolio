"""300 made-up weeks in four kinds of 75, from a seed no tuning has seen. Run: python -m slowfault.count"""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from . import finder, methods, repair, sim
from .scenarios import KINDS, random_week

PER_KIND = 75
COUNT_SEED = 910_000
TUNING_SEED = 5_000
RESULT = Path(__file__).with_name("count.json")
OUTCOMES = ["right", "wrong", "cannot_tell", "none"]


def _outcome(named: str | None, truth: str | None, cannot_tell: bool = False) -> str:
    if cannot_tell:
        return "cannot_tell"
    if named is None:
        return "none"
    return "right" if named == truth else "wrong"


def one_week(job: tuple[str, int]) -> dict:
    kind, seed = job
    scenario, truth = random_week(kind, seed)
    world = sim.simulate(scenario)
    obs = sim.observe(world)
    found = finder.find(obs)
    named = found.causes[0] if found.verdict == "one" else None
    out = {
        "kind": kind,
        "finder": _outcome(named, truth, found.verdict == "cannot_tell"),
        "last_change": _outcome(methods.last_change(found), truth),
        "common_change": _outcome(methods.common_change(obs, found), truth),
        "spans": 0, "inside": 0, "listed": 0, "would_fail": 0, "unlisted_failed": 0,
    }
    if named is not None and named == truth:
        horizon = sim.NOW_HOUR + 14 * 24
        listed = set()
        for f in repair.forecasts(obs, found):
            if f.middle is None:
                continue
            listed.add(f.customer)
            fails = [h for h in world.fail_hours[f.customer] if h >= sim.NOW_HOUR]
            out["listed"] += 1
            out["would_fail"] += bool(fails and fails[0] < horizon)
            out["spans"] += 1
            latest = f.latest if f.latest is not None else float("inf")
            out["inside"] += bool(fails and f.earliest - 1 <= fails[0] <= latest + 1)
        for c in repair.recipients_not_failed(found):
            if c not in listed and any(sim.NOW_HOUR <= h < sim.NOW_HOUR + 7 * 24 for h in world.fail_hours[c]):
                out["unlisted_failed"] += 1
    return out


def run(seed: int = COUNT_SEED, per_kind: int = PER_KIND, workers: int | None = None) -> dict:
    jobs = [(kind, seed + n) for kind in KINDS for n in range(per_kind)]
    started = time.monotonic()
    with ProcessPoolExecutor(workers or min(2, os.cpu_count() or 1)) as pool:
        weeks = list(pool.map(one_week, jobs, chunksize=5))
    kinds = []
    for kind, label in KINDS.items():
        mine = [w for w in weeks if w["kind"] == kind]
        kinds.append({
            "kind": kind, "label": label, "weeks": len(mine),
            **{m: {o: sum(w[m] == o for w in mine) for o in OUTCOMES}
               for m in ("finder", "last_change", "common_change")},
        })
    total = {k: sum(w[k] for w in weeks) for k in ("spans", "inside", "listed", "would_fail", "unlisted_failed")}
    return {"seed": seed, "per_kind": per_kind, "made": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            "seconds": round(time.monotonic() - started, 1), "kinds": kinds, "forecast": total}


if __name__ == "__main__":
    tuning = "--tuning" in sys.argv
    result = run(TUNING_SEED if tuning else COUNT_SEED)
    text = json.dumps(result, indent=1)
    if not tuning:
        RESULT.write_text(text + "\n")
    print(text)
