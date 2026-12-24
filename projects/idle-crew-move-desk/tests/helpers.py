from datetime import date

from movedesk.check import Settings, check
from movedesk.plan import make_plan
from movedesk.tables import COLUMNS, Data, Workdays

TODAY = date(2026, 3, 10)  # a Tuesday
wd = Workdays(TODAY)


def day(i):
    return wd.day(i).isoformat()


def crew(t, name, job, start, end, hours, tons, nxt=None, at=None):
    """Adds a crew. `hours` and `tons` list the last working days, the last entry is yesterday."""
    t["calendar"].append(f"E-{name}-1,{name},{job},{day(start)},{day(end)},1")
    if nxt:
        t["calendar"].append(f"E-{name}-2,{name},{nxt[0]},{day(nxt[1])},{day(nxt[2])},1")
    t["machines"].append(f"{name},S{name},Jaw")
    lat, lon = at or next(j.split(",")[3:5] for j in t["jobs"] if j.startswith(job + ","))
    meter = 1000.0
    t["readings"].append(f"S{name},{day(-len(hours) - 1)},{meter},0,{lat},{lon}")
    for i, h in enumerate(hours):
        meter += h
        t["readings"].append(f"S{name},{day(i - len(hours))},{meter},{h / 4},{lat},{lon}")
    for i, amount in enumerate(tons):
        if amount:
            t["tons_log"].append(f"{day(i - len(tons))},{name},{job},{amount}")


def job(t, code, tons, ready=-20, lat=30.0, lon=-85.0):
    t["jobs"].append(f"{code},Site {code},GA,{lat},{lon},{tons},{'' if ready is None else day(ready)}")


def empty():
    return {name: [",".join(cols)] for name, cols in COLUMNS.items()}


def text(t):
    return {name: "\n".join(rows) + "\n" for name, rows in t.items()}


def run(t, **cfg):
    settings = Settings(TODAY, **cfg)
    data = Data(text(t))
    crews, days = check(data, settings)
    return {c.name: c for c in crews}, make_plan(data, settings, days, crews), data, days
