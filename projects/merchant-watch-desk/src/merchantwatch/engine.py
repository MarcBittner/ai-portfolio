"""Monitors over daily merchant figures, the alerts they open, and how good those alerts were."""
from statistics import median

from merchantwatch.data import ONSET

RATES = {"late_rate": ("first_late", "first_due"), "refund_rate": ("refunds", "orders"),
         "dispute_rate": ("disputes", "orders")}
LABELS = {"late_rate": "Missed first instalments", "refund_rate": "Refunds", "dispute_rate": "Disputes",
          "volume_jump": "Order volume jump"}
BASELINE = 28
QUIET = 7
DEFAULTS = [
    {"key": "late_rate", "window": 14, "threshold": 0.12, "min_orders": 100},
    {"key": "refund_rate", "window": 14, "threshold": 0.12, "min_orders": 100},
    {"key": "dispute_rate", "window": 14, "threshold": 0.025, "min_orders": 100},
    {"key": "volume_jump", "window": 7, "threshold": 1.8, "min_orders": 100},
]


def reading(series, monitor, day):
    """The value on a day and the orders it rests on, or None before there is enough history."""
    window = monitor["window"]
    if day + 1 < window:
        return None
    recent = series[day + 1 - window:day + 1]
    orders = sum(r["orders"] for r in recent)
    if monitor["key"] == "volume_jump":
        before = series[max(0, day + 1 - window - BASELINE):day + 1 - window]
        usual = sum(r["orders"] for r in before) / BASELINE if len(before) == BASELINE else 0
        return (orders / window / usual, orders) if usual else None
    top, bottom = RATES[monitor["key"]]
    total = sum(r[bottom] for r in recent)
    return (sum(r[top] for r in recent) / total, orders) if total else None


def alerts(merchants, monitors):
    """One alert when a monitor starts firing; the same one stays until it has been quiet for a week."""
    found = []
    for merchant in merchants:
        for monitor in monitors:
            quiet = QUIET
            for day in range(len(merchant["series"])):
                now = reading(merchant["series"], monitor, day)
                firing = bool(now) and now[1] >= monitor["min_orders"] and now[0] >= monitor["threshold"]
                if firing and quiet >= QUIET:
                    found.append({"id": f"{monitor['key']}:{merchant['id']}:{day}", "monitor": monitor["key"],
                                  "merchant": merchant["id"], "name": merchant["name"], "day": day,
                                  "value": round(now[0], 4), "threshold": monitor["threshold"], "orders": now[1]})
                quiet = 0 if firing else quiet + 1
    return sorted(found, key=lambda a: (-a["day"], a["id"]))


def score(merchants, found):
    """Only for the sample, where we know which merchants have a planted problem and from which day."""
    days = {}
    false = []
    for alert in found:
        onset = ONSET.get(alert["merchant"])
        if onset is not None and alert["day"] >= onset:
            wait = alert["day"] - onset
            days[alert["merchant"]] = min(wait, days.get(alert["merchant"], wait))
        else:
            false.append(alert["merchant"])
    planted = [m["id"] for m in merchants if m["id"] in ONSET]
    return {"alerts": len(found), "caught": len(days), "planted": len(planted), "days_to_alert": days,
            "median_days": median(days.values()) if days else None,
            "false_alerts": len(false), "false_merchants": sorted(set(false))}
