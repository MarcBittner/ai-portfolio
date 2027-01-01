"""Did an account close on the last day? The day ends at midnight where the person worked."""

import zoneinfo
from datetime import UTC, date, datetime, time, timedelta

# Use the pinned tzdata package, not the machine's: Alberta's rule changed in 2026 and old copies differ.
zoneinfo.reset_tzpath(to=[])

ZONES = {"Denver": "America/Denver", "Calgary": "America/Edmonton", "Pune": "Asia/Kolkata"}


def local(moment: datetime, office: str) -> datetime:
    return moment.astimezone(zoneinfo.ZoneInfo(ZONES[office]))


def judge(closed_at: datetime, last_day: date, office: str) -> dict:
    here = local(closed_at, office)
    midnight = datetime.combine(last_day + timedelta(days=1), time(0), zoneinfo.ZoneInfo(ZONES[office]))
    hours = (closed_at.astimezone(UTC) - midnight.astimezone(UTC)).total_seconds() / 3600
    result = "late" if hours > 0 else "early" if here.date() < last_day else "same day"
    return {"result": result, "hours": hours, "local": here.strftime("%Y-%m-%d %H:%M")}
