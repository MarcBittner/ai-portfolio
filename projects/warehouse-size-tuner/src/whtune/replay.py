"""Replay a day of query history at a given size and auto-suspend, and the guard that decides
whether a proposed setting may ship. The same guard checks the model's proposal and the
deterministic tuner's."""

from __future__ import annotations

import math

from whtune.history import CREDITS, Query, exec_seconds

RESUME_S = 1.5
MIN_BILL_S = 60
MIN_SAVING = 0.05
MAX_P95_RISE = 0.10
SUSPEND_RANGE = (30, 86_400)
DOLLARS_PER_CREDIT = 3.0


class Rejected(ValueError):
    pass


def _p(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def simulate(qs: list[Query], size: str, suspend: int) -> dict:
    awake_until = -1.0
    segments: list[list[float]] = []
    lat, spills, cold = [], 0, 0
    for q in qs:
        secs, spilled = exec_seconds(q.work, q.serial, q.mem, size)
        if q.start > awake_until:
            cold += 1
            secs += RESUME_S
            segments.append([q.start, q.start])
        end = q.start + secs
        awake_until = max(awake_until, end + suspend)
        segments[-1][1] = awake_until
        lat.append(secs)
        spills += spilled
    billed = math.fsum(max(b - a, MIN_BILL_S) for a, b in segments)
    credits = round(billed / 3600 * CREDITS[size], 2)
    return {"size": size, "auto_suspend": suspend, "credits": credits,
            "dollars": round(credits * DOLLARS_PER_CREDIT, 2),
            "billed_hours": round(billed / 3600, 2), "busy_hours": round(math.fsum(lat) / 3600, 2),
            "p50_s": round(_p(lat, 0.5), 2), "p95_s": round(_p(lat, 0.95), 2),
            "spills": spills, "cold_starts": cold, "queries": len(qs),
            "segments": [[round(a), round(b)] for a, b in segments]}


def validate(proposal: dict) -> tuple[str, int]:
    if not isinstance(proposal, dict):
        raise Rejected("the proposal is not an object")
    size, suspend = proposal.get("size"), proposal.get("auto_suspend")
    if not isinstance(size, str) or size.upper() not in CREDITS:
        raise Rejected(f"unknown warehouse size {size!r}")
    if isinstance(suspend, bool) or not isinstance(suspend, int):
        raise Rejected(f"auto_suspend must be a whole number of seconds, got {suspend!r}")
    if suspend == 0:
        raise Rejected("auto_suspend 0 means the warehouse never suspends")
    if not SUSPEND_RANGE[0] <= suspend <= SUSPEND_RANGE[1]:
        raise Rejected(f"auto_suspend must be {SUSPEND_RANGE[0]}-{SUSPEND_RANGE[1]} seconds")
    return size.upper(), suspend


def check(current: dict, proposed: dict) -> None:
    if (proposed["size"], proposed["auto_suspend"]) == (current["size"], current["auto_suspend"]):
        raise Rejected("the proposal changes nothing")
    if proposed["spills"] > current["spills"]:
        raise Rejected(f"{proposed['spills'] - current['spills']} queries would spill to disk "
                       f"at {proposed['size']}")
    limit = round(current["p95_s"] * (1 + MAX_P95_RISE), 2)
    if proposed["p95_s"] > limit:
        raise Rejected(f"p95 latency rises to {proposed['p95_s']}s (limit {limit}s)")
    saving = 1 - proposed["credits"] / current["credits"]
    if saving < MIN_SAVING:
        word = "costs more" if saving < 0 else "saves too little"
        raise Rejected(f"it {word}: {proposed['credits']} vs {current['credits']} credits/day")


def verify(qs: list[Query], wh: dict, proposal: dict) -> dict:
    size, suspend = validate(proposal)
    current = simulate(qs, wh["size"], wh["auto_suspend"])
    proposed = simulate(qs, size, suspend)
    check(current, proposed)
    return {"current": current, "proposed": proposed,
            "saving_pct": round(100 * (1 - proposed["credits"] / current["credits"]), 1)}
