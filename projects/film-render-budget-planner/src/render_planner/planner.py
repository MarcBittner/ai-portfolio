"""Pick a model and tier per shot under a credit budget, then schedule on provider slots."""

import math

from render_planner.catalog import PROVIDERS, options


def choose(shots: list[dict], budget: float, down: frozenset = frozenset()) -> dict:
    """Greedy: start every shot on its cheapest option, then buy the best quality-per-credit upgrades."""
    opts = [options(s["secs"], s["need"], down) for s in shots]
    if any(not o for o in opts):
        return {"feasible": False, "reason": "a shot has no model that can render it", "picks": []}
    picks = [min(o, key=lambda x: (x["cost"], -x["quality"])) for o in opts]
    floor = math.fsum(p["cost"] for p in picks)
    if floor > budget:
        return {"feasible": False, "reason": "budget below the cheapest possible plan",
                "min_budget": round(floor, 2), "picks": picks}
    left = budget - floor
    while True:
        best = None
        for i, (s, o) in enumerate(zip(shots, opts, strict=True)):
            cur = picks[i]
            for c in o:
                dq, dc = s["secs"] * (c["quality"] - cur["quality"]), c["cost"] - cur["cost"]
                if dq <= 1e-9 or dc > left + 1e-9:
                    continue
                ratio = dq / dc if dc > 1e-9 else math.inf
                if best is None or ratio > best[0]:
                    best = (ratio, i, c)
        if best is None:
            break
        _, i, c = best
        left -= c["cost"] - picks[i]["cost"]
        picks[i] = c
    return {"feasible": True, "picks": picks, "spent": budget - left}


def schedule(shots: list[dict], picks: list[dict]) -> dict:
    """Longest-first list scheduling on each provider's slots; returns per-shot start/end seconds."""
    free = {pid: [0.0] * p["slots"] for pid, p in PROVIDERS.items()}
    order = sorted(range(len(shots)), key=lambda i: -picks[i]["render_s"])
    timeline = [None] * len(shots)
    for i in order:
        slots = free[picks[i]["provider"]]
        k = min(range(len(slots)), key=slots.__getitem__)
        start = slots[k]
        slots[k] = start + picks[i]["render_s"]
        timeline[i] = {"slot": k, "start": round(start, 1), "end": round(slots[k], 1)}
    return {"timeline": timeline, "makespan_s": round(max(t["end"] for t in timeline), 1)}


def plan(shots: list[dict], budget: float, deadline_min: float, down: frozenset = frozenset()) -> dict:
    res = choose(shots, budget, down)
    if not res["feasible"]:
        return {**res, "shots": shots}
    picks = res["picks"]
    limit = deadline_min * 60
    sched = schedule(shots, picks)
    spent = sum(p["cost"] for p in picks)
    for _ in range(60):
        if sched["makespan_s"] <= limit:
            break
        late = max(range(len(shots)), key=lambda i: sched["timeline"][i]["end"])
        best = None
        for c in options(shots[late]["secs"], shots[late]["need"], down):
            if spent - picks[late]["cost"] + c["cost"] > budget + 1e-9 or c == picks[late]:
                continue
            trial = picks[:late] + [c] + picks[late + 1 :]
            ms = schedule(shots, trial)["makespan_s"]
            if ms < sched["makespan_s"]:
                key = (ms, -c["quality"])
                if best is None or key < best[0]:
                    best = (key, c)
        if best is None:
            break
        spent += best[1]["cost"] - picks[late]["cost"]
        picks[late] = best[1]
        sched = schedule(shots, picks)
    secs = sum(s["secs"] for s in shots)
    quality = math.fsum(s["secs"] * p["quality"] for s, p in zip(shots, picks, strict=True)) / secs
    rows = [
        {**s, **p, **t, "cost": round(p["cost"], 2), "render_s": round(p["render_s"], 1)}
        for s, p, t in zip(shots, picks, sched["timeline"], strict=True)
    ]
    return {
        "feasible": True,
        "shots": rows,
        "total_cost": round(spent, 2),
        "budget": budget,
        "film_secs": secs,
        "cost_per_finished_min": round(spent / (secs / 60), 2),
        "avg_quality": round(quality, 3),
        "makespan_min": round(sched["makespan_s"] / 60, 1),
        "deadline_min": deadline_min,
        "deadline_met": sched["makespan_s"] <= limit,
        "down": sorted(down),
    }


def sweep(shots: list[dict], deadline_min: float, down: frozenset = frozenset(), steps: int = 8) -> list[dict]:
    if any(not options(s["secs"], s["need"], down) for s in shots):
        return []
    floor = math.fsum(min(options(s["secs"], s["need"], down), key=lambda x: x["cost"])["cost"] for s in shots)
    ceil = math.fsum(max(options(s["secs"], s["need"], down), key=lambda x: x["quality"])["cost"] for s in shots)
    out = []
    for k in range(steps):
        b = floor + (ceil - floor) * k / (steps - 1)
        p = plan(shots, round(b, 2), deadline_min, down)
        out.append({"budget": round(b, 2), "feasible": p["feasible"],
                    **({"cost_per_finished_min": p["cost_per_finished_min"], "avg_quality": p["avg_quality"],
                        "makespan_min": p["makespan_min"], "deadline_met": p["deadline_met"]} if p["feasible"] else {})})
    return out
