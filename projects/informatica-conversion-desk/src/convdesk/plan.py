"""Estate inventory, delivery forecast and the client update."""
import datetime as dt
from collections import Counter
from functools import lru_cache

from .convert import RULES
from .estate import estate
from .mapping import PATTERNS, read

START = dt.date(2027, 1, 4)
MILESTONES = [("May milestone", dt.date(2027, 5, 14)), ("June fiscal year end", dt.date(2027, 6, 30))]
BUILD_HOURS = {"drafted": 3.0, "custom": 14.0}
NEEDS = {"staging": ["null-concat"], "lookup": ["lookup-first"], "latest": ["last-row"], "rollup": ["iif-default"],
         "upsert": ["null-concat", "lookup-first"], "drafted": [], "custom": []}


@lru_cache(maxsize=1)
def inventory() -> dict:
    found = Counter()
    for row in estate():
        found[read(row["xml"]).pattern] += 1
    return dict(found)


def forecast(rules: set, signed: list, engineers: int, review_hours: float) -> dict:
    counts = inventory()
    patterns, total, done = [], 0.0, 0
    for key, label in PATTERNS.items():
        n = counts.get(key, 0)
        ready = key not in ("drafted", "custom") and set(NEEDS[key]) <= rules
        if key in BUILD_HOURS:
            each = BUILD_HOURS[key] + review_hours
        else:
            each = review_hours if ready else 6.0 + review_hours
        hours = n * each
        total += hours
        done += key in signed
        patterns.append({"key": key, "label": label, "pipelines": n, "ready": ready, "signed": key in signed,
                         "hours_each": round(each, 2), "hours": round(hours), "rules": NEEDS[key]})
    per_week = engineers * 30
    weeks = total / per_week
    finish = START + dt.timedelta(days=round(weeks * 7))
    capacity = [{"name": name, "date": day.isoformat(), "met": finish <= day,
                 "short_hours": max(0, round(total - per_week * ((day - START).days / 7)))} for name, day in MILESTONES]
    return {"pipelines": sum(counts.values()), "patterns": patterns, "hours": round(total), "weeks": round(weeks, 1),
            "finish": finish.isoformat(), "milestones": capacity, "signed_patterns": done}


def update(f: dict, engineers: int) -> str:
    ready = sum(p["pipelines"] for p in f["patterns"] if p["ready"])
    signed = sum(p["pipelines"] for p in f["patterns"] if p["signed"])
    hand = sum(p["pipelines"] for p in f["patterns"] if p["key"] == "custom")
    june = f["milestones"][1]
    lines = [f"Migration status: {f['pipelines']:,} pipelines in scope.",
             f"- A tested conversion rule set covers {ready:,} of them.",
             f"- Patterns with signed test evidence cover {signed:,}.",
             f"- {hand:,} contain custom code and will be converted by hand.",
             f"- With {engineers} engineers the forecast finish is {f['finish']}."]
    if june["met"]:
        lines.append("- This is inside the June 30 fiscal year end.")
    else:
        lines.append(f"- This misses June 30 by about {june['short_hours']:,} engineer hours. Choices: add people, "
                     "move low-use pipelines after year end, or agree a narrower first cutover.")
    open_rules = sorted({RULES[r][0] for p in f["patterns"] if not p["ready"] for r in p["rules"]})
    if open_rules:
        lines.append(f"- Open design decisions: {'; '.join(open_rules)}.")
    lines.append("Sample-row evidence is not a production reconciliation; full-volume checks come before cutover.")
    return "\n".join(lines)
