from .issues import ISSUES, check
from .model import (
    ADDED_COST,
    CONDITIONS,
    FIELD_HOURS,
    MAX_FALSE_PER_100,
    MIN_ACRES_HOUR,
    MIN_HOURS,
    MIN_MARGIN_M,
    SENSORS,
    Design,
    acres_per_hour,
    false_stops,
    margin,
)

SPEEDS = [x / 2 for x in range(10, 25)]
FRAMES = range(1, 7)


def evaluate(design: Design) -> dict:
    acres = acres_per_hour(design.speed_mph)
    rows = []
    for key, name in CONDITIONS.items():
        m = margin(design, key)
        f = false_stops(design, key)
        hours = FIELD_HOURS[key]
        reasons = []
        if m < MIN_MARGIN_M:
            reasons.append(f"stops {m:.1f} m short of the person, needs {MIN_MARGIN_M:.1f} m to spare")
        if f > MAX_FALSE_PER_100:
            reasons.append(f"{f:.1f} false stops per 100 acres, limit {MAX_FALSE_PER_100:.1f}")
        if hours < MIN_HOURS:
            reasons.append(f"only {hours} field hours, needs {MIN_HOURS}")
        if m < MIN_MARGIN_M:
            verdict = "Do not run"
        elif reasons:
            verdict = "Supervised only"
        else:
            verdict = "Operator-free"
        rows.append(
            {
                "key": key,
                "condition": name,
                "margin_m": round(m, 1),
                "false_stops": round(f, 2),
                "hours": hours,
                "verdict": verdict,
                "reasons": reasons,
            }
        )
    released = [r["condition"] for r in rows if r["verdict"] == "Operator-free"]
    if not released:
        decision = "Hold the feature"
    elif len(released) == len(rows):
        decision = "Release in all conditions"
    else:
        decision = "Release with operating limits"
    return {
        "decision": decision,
        "released": released,
        "acres_per_hour": round(acres, 1),
        "meets_productivity": acres >= MIN_ACRES_HOUR,
        "conditions": rows,
    }


def trade_study() -> list[dict]:
    """Per sensor set, at 30 acres/hour or more: most conditions released, then most field issues passed."""
    out = []
    for sensors, name in SENSORS.items():
        options = []
        for speed in SPEEDS:
            if acres_per_hour(speed) < MIN_ACRES_HOUR:
                continue
            for frames in FRAMES:
                design = Design(sensors, speed, frames)
                result = evaluate(design)
                passed = sum(check(i, design)["result"] == "Pass" for i in ISSUES)
                rows = result["conditions"]
                key = (len(result["released"]), passed, min(r["margin_m"] for r in rows), -speed)
                options.append((key, speed, frames, result, passed))
        _, speed, frames, result, passed = max(options, key=lambda o: o[0])
        out.append(
            {
                "sensors": sensors,
                "name": name,
                "added_cost": ADDED_COST[sensors],
                "speed_mph": speed,
                "frames": frames,
                "released": result["released"],
                "issues_passed": passed,
                "acres_per_hour": result["acres_per_hour"],
            }
        )
    return out
