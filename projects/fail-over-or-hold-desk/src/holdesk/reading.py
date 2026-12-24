"""Judges a cutover from what is measured after it, and carries the result into a new plan."""

from datetime import timedelta

from .checks import apply_fix
from .models import Scenario
from .plan import Planner


def take_reading(s: Scenario, service_id: str, minutes: int, connected: int, failing_pct: float) -> dict:
    p = Planner(s)
    checks = p.checks(s.repair)
    picks = p.solve(s.repair, checks)
    if service_id not in picks:
        raise ValueError(f"No service '{service_id}'")
    pick = picks[service_id]
    x, moved = pick.service, pick.moved
    if not moved:
        raise ValueError(f"{x.label} is not moving in this plan, so there is nothing to measure")
    if connected > moved:
        raise ValueError(f"Only {moved:,} users of {x.label} are moving, so {connected:,} cannot be connected")

    planned, f, h = x.signins_per_min, x.failing_pct / 100, failing_pct / 100
    open_for = minutes - s.dns
    expected = min(moved, max(0, open_for) * planned)
    base = {"service": x.id, "label": x.label, "moved": moved, "expected": expected, "connected": connected}
    if open_for <= 0:
        return base | {
            "verdict": "wait", "rate": None, "options": [], "next": None,
            "reason": f"DNS needs {s.dns} minutes to move users. Read again after that.",
        }

    rate = connected / open_for
    waiting = moved - connected
    rest = max(0, s.repair - pick.cutover - minutes)
    going_on = None
    if not waiting:
        going_on = moved * h * rest
    elif rate:
        going_on = waiting**2 / (2 * rate) + moved * h * rest
    choices = [{"id": "continue", "label": "Keep going", "lost": going_on,
                "how": f"{waiting:,} still waiting at {rate:.0f} sign-ins a minute"}]
    if waiting and connected:
        back = waiting * s.dns + waiting**2 / (2 * planned) + waiting * f * rest + connected * h * rest
        choices.append({"id": "return_waiting", "label": "Send the waiting users back", "lost": back,
                        "how": f"{connected:,} stay at {s.west_name}, {waiting:,} return to {s.east_name}"})
    choices.append({"id": "back_out", "label": "Back out completely",
                    "lost": moved * s.dns + moved**2 / (2 * planned) + moved * f * rest,
                    "how": f"all {moved:,} drop once more and return to {s.east_name}"})
    best = min((c for c in choices if c["lost"] is not None), key=lambda c: c["lost"])
    for c in choices:
        c["lost"] = None if c["lost"] is None else round(c["lost"])
    reason = (f"Expected {expected:,} users after {minutes} minutes, {connected:,} are in."
              f" The real rate is {rate:.0f} sign-ins a minute, the plan had {planned:,}.")
    return base | {
        "verdict": best["id"], "rate": round(rate, 1), "options": choices, "reason": reason,
        "next": _carry_on(s, p, checks, picks, service_id, minutes, connected, rate, best["id"]),
    }


def _carry_on(s, p, checks, picks, service_id, minutes, connected, rate, verdict) -> Scenario | None:
    """The scenario as it stands now. Other cutovers and fixes due by now are taken as done to plan."""
    now = picks[service_id].cutover + minutes
    if now >= s.repair:
        return None
    west = p.west
    for x in p.services:
        fixes = {f.id: f for f in checks[x.id].fixes}
        for done in picks[x.id].fixes:
            if done["end"] <= now:
                west = apply_fix(p.east, west, fixes[done["id"]])[0]
    services = []
    for x in s.services:
        pick, change = picks[x.id], {}
        if x.id == service_id:
            gone = {"continue": pick.moved, "return_waiting": connected, "back_out": 0}[verdict]
            change = {"signins_per_min": max(1, round(rate)), "pinned": x.pinned or verdict == "back_out"}
        else:
            gone = pick.moved if pick.moved and pick.cutover <= now else 0
        if x.waf_exception:
            left = max(0, x.waf_exception.minutes - now)
            change["waf_exception"] = x.waf_exception.model_copy(update={"minutes": left})
        services.append(x.model_copy(update=change | {
            "east_users": x.east_users - gone, "west_users": x.west_users + gone,
        }))
    return s.model_copy(update={
        "services": services, "west_conf": west.render(), "elapsed": min(2880, s.elapsed + now),
        "repair": s.repair - now, "approval": 0, "now": s.now + timedelta(minutes=now),
    })
