"""Keep or roll back: bookings in 10-minute steps after a release against the usual count for the same steps."""
from math import sqrt


def _judge(expected, actual):
    e, a = sum(expected[: len(actual)]), sum(actual)
    drop = (e - a) / e
    z = (e - a) / sqrt(e)
    if drop >= 0.15 and z >= 3:
        return "roll_back", drop, z
    if drop >= 0.10 or z >= 2:
        return "watch", drop, z
    return "keep", drop, z


def call(expected, actual):
    if len(actual) < 3:
        return {"decision": "too_soon", "minutes": len(actual) * 10, "drop_percent": None, "first_roll_back_minute": None,
                "reason": "Under 30 minutes of figures. Wait, unless the site shows errors."}
    decision, drop, z = _judge(expected, actual)
    first = next((i * 10 for i in range(3, len(actual) + 1) if _judge(expected, actual[:i])[0] == "roll_back"), None)
    gap = f"{abs(drop):.0%} {'below' if drop > 0 else 'above'} usual over {len(actual) * 10} minutes"
    reason = {
        "roll_back": f"Bookings are {gap}. A gap this large is very unlikely to be chance. Roll back, then look.",
        "watch": f"Bookings are {gap}. Not enough to roll back. Keep someone on it for another 20 minutes.",
        "keep": f"Bookings are {gap}, inside normal variation. Keep the release.",
    }[decision]
    return {"decision": decision, "minutes": len(actual) * 10, "drop_percent": round(drop * 100, 1), "first_roll_back_minute": first, "reason": reason}
