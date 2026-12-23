"""The rules the screen enforces. Also used by the scheduled alert function in infra/."""
from datetime import date, timedelta

DUE_DAYS = {"critical": 15, "high": 30, "medium": 90, "low": 180}


def due_date(found: str, severity: str) -> str:
    return (date.fromisoformat(found) + timedelta(days=DUE_DAYS[severity])).isoformat()


def window_problem(server: dict, when: str, releases: list[dict], windows: dict, servers: list[dict],
                   today: str) -> str:
    """Why this server cannot be patched on this date, or an empty string."""
    d = date.fromisoformat(when)
    if when <= today:
        return "The window must be after today."
    if d.weekday() >= 5:
        return "No one is on call at the weekend. Pick a weekday."
    for r in releases:
        if abs((d - date.fromisoformat(r["date"])).days) <= 1:
            return f"Collides with '{r['name']}' on {r['date']}. Keep one clear day either side."
    for other in servers:
        if other["id"] != server["id"] and other["group"] == server["group"] and windows.get(other["id"]) == when:
            return f"{other['id']} is patched that day. Patch one of the pair at a time so the site stays up."
    return ""


def plan(servers: list[dict], releases: list[dict], windows: dict, today: str) -> dict:
    out = dict(windows)
    for s in servers:
        if not s["pending"] or s["id"] in out:
            continue
        d = date.fromisoformat(today)
        for _ in range(60):
            d += timedelta(days=1)
            if not window_problem(s, d.isoformat(), releases, out, servers, today):
                out[s["id"]] = d.isoformat()
                break
    return out


def overdue(items: list[dict], today: str) -> list[dict]:
    return [i for i in items if i["status"] == "open" and i["due"] < today]
