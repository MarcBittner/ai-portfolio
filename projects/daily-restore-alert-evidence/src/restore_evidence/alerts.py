"""Inject a known bad signal and follow it: does the rule fire, in time, and reach a person who is on call?"""

from __future__ import annotations

from .estate import Environment

THRESHOLD = 5.0
HOLD_MINUTES = 5
PAGE_MINUTES = 2
ROTATIONS = {"platform-oncall": True, "legacy-ops": False}


def rule_for(faults: set[str]) -> dict:
    return {
        "name": "api-5xx-rate-high",
        "threshold_percent": 40.0 if "threshold_drift" in faults else THRESHOLD,
        "for_minutes": HOLD_MINUTES,
        "route": "legacy-ops" if "dead_route" in faults else "platform-oncall",
        "silenced": "silence_left_on" in faults,
    }


def alert_test(env: Environment, faults: set[str]) -> dict:
    rule = rule_for(faults)
    signal = [0.4] * 3 + [22.0] * 20
    streak, fired_at = 0, None
    for minute, value in enumerate(signal[3:], start=1):
        streak = streak + 1 if value > rule["threshold_percent"] else 0
        if streak >= rule["for_minutes"]:
            fired_at = minute
            break
    limit = env.targets["alert_minutes"]
    problems: list[str] = []
    paged_at = None
    if fired_at is None:
        problems.append(f"alert never fired: threshold is {rule['threshold_percent']:g} percent, test signal was 22")
    elif rule["silenced"]:
        problems.append("alert fired but a silence is still in place, nobody was paged")
    elif not ROTATIONS[rule["route"]]:
        problems.append(f"alert fired but routes to {rule['route']}, which has nobody on call")
    else:
        paged_at = fired_at + PAGE_MINUTES
        if paged_at > limit:
            problems.append(f"page arrived after {paged_at} minutes, standard is {limit}")
    return {
        "observed": {"rule": rule, "fired_after_minutes": fired_at, "paged_after_minutes": paged_at},
        "required": {"paged_within_minutes": limit, "route_has_on_call": True},
        "problems": problems,
    }
