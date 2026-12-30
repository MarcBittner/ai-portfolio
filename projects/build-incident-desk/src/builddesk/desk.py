"""Invented tickets and incidents, repeat patterns, and the end-of-shift handover note."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from .triage import BY_ID

ZONES = [("Sydney", "Australia/Sydney"), ("Berlin", "Europe/Berlin"), ("New York", "America/New_York"), ("UTC", "UTC")]
OWNERS = ("AU", "EMEA", "US")

_T = [  # day of March 2026, customer, cause, engineers blocked, minutes each
    (2, "robotics-co", "lost-blob", 12, 25), (2, "bank-co", "auth", 3, 20), (3, "game-studio", "oom", 2, 45),
    (3, "robotics-co", "lost-blob", 9, 30), (4, "chip-co", "capacity", 20, 15), (4, "game-studio", "lost-blob", 6, 20),
    (5, "bank-co", "cert", 30, 35), (5, "chip-co", "deadline", 8, 25), (6, "robotics-co", "lost-blob", 14, 20),
    (6, "maps-co", "unavailable", 5, 10), (9, "chip-co", "capacity", 25, 20), (9, "maps-co", "code", 1, 30),
    (9, "game-studio", "oom", 3, 40), (10, "chip-co", "capacity", 18, 10),
]
TICKETS = [{"id": f"T-{101 + i}", "day": f"2026-03-{d:02d}", "customer": c, "cause": k, "engineers": e, "minutes": m} for i, (d, c, k, e, m) in enumerate(_T)]

INCIDENTS = [
    {"id": "INC-41", "title": "Builds fail on a missing cached file", "customer": "robotics-co", "severity": "high", "status": "mitigated",
     "known": "Eviction retries get the builds through. The lost digests were all older than 40 minutes.",
     "unknown": "Why entries were evicted while a build still needed them.",
     "next_step": "Compare the eviction log with the two longest builds of the day.", "owner": "EMEA", "update_by": "09:00"},
    {"id": "INC-42", "title": "Queue time rose from seconds to 6 minutes", "customer": "chip-co", "severity": "high", "status": "open",
     "known": "RESOURCE_EXHAUSTED during the customer's nightly build. Executor count stayed flat.",
     "unknown": "Whether the autoscaler hit its ceiling or never saw the queue.",
     "next_step": "", "owner": "", "update_by": ""},
]


def patterns(tickets: list[dict] = TICKETS) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for t in tickets:
        groups.setdefault(t["cause"], []).append(t)
    out = [{"cause": k, "title": BY_ID[k]["title"], "side": BY_ID[k]["side"], "tickets": [t["id"] for t in g], "count": len(g),
            "customers": sorted({t["customer"] for t in g}), "hours": round(sum(t["engineers"] * t["minutes"] for t in g) / 60, 1),
            "recurring": len(g) >= 3, "fix": BY_ID[k]["fix"]} for k, g in groups.items()]
    return sorted(out, key=lambda p: (not p["recurring"], -p["hours"]))


def clocks(day: date) -> list[dict]:
    end = datetime.combine(day, time(17, 0), ZoneInfo("Australia/Sydney")).astimezone(UTC)
    return [{"place": place, "time": end.astimezone(ZoneInfo(zone)).strftime("%a %H:%M")} for place, zone in ZONES]


def gaps(incident: dict) -> list[str]:
    missing = []
    if incident.get("owner") not in OWNERS:
        missing.append("no owner")
    if not incident.get("next_step", "").strip():
        missing.append("no next step")
    if not incident.get("unknown", "").strip():
        missing.append("does not say what is still unknown")
    if incident.get("severity") == "high" and not incident.get("update_by", "").strip():
        missing.append("no time for the next customer update")
    return missing


def handover(incidents: list[dict], day: date) -> dict:
    live = sorted((i for i in incidents if i.get("status") != "resolved"), key=lambda i: i.get("severity") != "high")
    problems = [{"id": i["id"], "missing": m} for i in live if (m := gaps(i))]
    times = clocks(day)
    head = f"Handover from the Australian shift, {day.isoformat()}\n" + " | ".join(f"{c['place']} {c['time']}" for c in times)
    blocks = [
        f"{i['id']} [{i['severity']}, {i['status']}] {i['title']} ({i['customer']})\n"
        f"Known: {i['known'] or '-'}\nNot known yet: {i['unknown']}\n"
        f"Next: {i['next_step'].rstrip('. ')}. Owner: {i['owner']}." + (f" Customer update by {i['update_by']} (owner's local time)." if i["update_by"] else "")
        for i in live
    ]
    note = "\n\n".join([head, *(blocks or ["Nothing open."])])
    return {"ready": not problems, "problems": problems, "note": "" if problems else note, "clocks": times, "open": len(live)}
