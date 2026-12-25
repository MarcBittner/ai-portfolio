"""One invented campaign week: what the detector heard, what four stations logged, and what came in too late."""
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

CAMPAIGN = "Larkfield Kettles, Oct 26 to Nov 1"
ZONES = {"WQZ7": "America/New_York", "KVX4": "America/Chicago", "KJT9": "America/Phoenix", "KLO2": "America/Los_Angeles"}
DAYS = ["2026-10-26", "2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01"]
MON, TUE, WED, THU, FRI, SAT, SUN = DAYS
HERO, SHORT = "LARK30A", "LARK15B"

# line, name, station, creative, first, last, from, to, rate, spots
LINES = [
    ("L-101", "Early news", "WQZ7", HERO, MON, FRI, "18:00", "20:00", 850, 5),
    ("L-102", "Any time", "WQZ7", HERO, MON, SUN, "06:00", "30:00", 140, 8),
    ("L-103", "Weekend late", "WQZ7", SHORT, SAT, SUN, "20:00", "29:00", 220, 3),
    ("L-201", "Prime", "KVX4", HERO, MON, FRI, "19:00", "22:00", 1200, 4),
    ("L-202", "Any time", "KVX4", HERO, MON, SUN, "06:00", "30:00", 110, 6),
    ("L-301", "Morning", "KJT9", SHORT, MON, SUN, "06:00", "09:00", 175, 7),
    ("L-302", "Evening", "KJT9", HERO, THU, SUN, "17:00", "23:00", 400, 4),
    ("L-401", "Late news", "KLO2", HERO, MON, FRI, "22:00", "25:00", 950, 5),
    ("L-402", "Weekend sports", "KLO2", HERO, SAT, SUN, "12:00", "19:00", 1600, 3),
]

AIRED = {
    "WQZ7": [(MON, "10:14:30", HERO), (MON, "18:12:20", HERO), (TUE, "14:22:10", HERO), (TUE, "18:41:05", HERO),
             (WED, "11:05:00", HERO), (WED, "19:08:40", HERO), (THU, "18:26:10", HERO), (THU, "26:17:40", HERO),
             (FRI, "09:48:15", HERO), (FRI, "19:33:50", HERO), (SAT, "13:30:20", HERO), (SAT, "21:15:00", SHORT),
             (SAT, "25:30:10", SHORT), (SAT, "25:30:40", SHORT), (SUN, "16:02:45", HERO), (SUN, "23:51:30", HERO)],
    "KVX4": [(MON, "08:31:00", HERO), (MON, "19:21:30", HERO), (TUE, "12:19:45", HERO), (TUE, "20:44:05", HERO),
             (WED, "21:10:50", HERO), (THU, "15:40:20", HERO), (THU, "22:40:15", HERO), (FRI, "10:02:35", HERO),
             (SAT, "17:25:10", HERO)],
    "KJT9": [(MON, "07:12:00", SHORT), (TUE, "07:44:30", SHORT), (THU, "06:58:10", SHORT), (THU, "18:20:25", HERO),
             (FRI, "08:15:45", SHORT), (FRI, "19:45:00", HERO), (SAT, "07:31:20", SHORT), (SAT, "20:10:35", HERO),
             (SUN, "08:02:15", SHORT), (SUN, "21:35:50", HERO)],
    "KLO2": [(MON, "22:41:10", HERO), (WED, "23:12:30", HERO), (THU, "24:20:05", HERO), (FRI, "22:55:40", HERO),
             (SAT, "14:05:15", HERO), (SUN, "13:22:00", HERO), (SUN, "16:48:30", HERO)],
}
NOT_HEARD = ("KJT9", FRI, "19:45:00")
SECOND_HALF_PAST_ONE = ("WQZ7", SAT, "25:30:40")


def _utc(station: str, day: str, time: str) -> datetime:
    h, m, s = map(int, time.split(":"))
    d = date.fromisoformat(day) + timedelta(days=h // 24)
    again = (station, day, time) == SECOND_HALF_PAST_ONE
    return datetime(d.year, d.month, d.day, h % 24, m, s, tzinfo=ZoneInfo(ZONES[station]), fold=again).astimezone(UTC)


def _log(station: str, day: str, revision: int, *spots: tuple[str, str]) -> dict:
    return {"kind": "log", "station": station, "date": day, "revision": revision, "spots": [list(s) for s in spots]}


def _line(row: tuple, revision: int = 1, rate: int | None = None) -> dict:
    names = ("line", "name", "station", "creative", "first", "last", "from", "to", "rate", "spots")
    raw = dict(zip(names, row, strict=True))
    return {"kind": "line", "revision": revision, **raw, "rate": raw["rate"] if rate is None else rate}


def _detections() -> list[dict]:
    out, n = [], 100
    for station, spots in AIRED.items():
        for i, (day, time, creative) in enumerate(spots):
            n += 1
            if (station, day, time) != NOT_HEARD:
                at = _utc(station, day, time) + timedelta(seconds=(i * 7) % 23 - 9)  # Station clocks are a few seconds off.
                out.append({"kind": "detection", "id": f"d-{n}", "station": station,
                            "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "creative": creative})
    return out


def _spots(station: str, day: str) -> list[tuple[str, str]]:
    return [(time, creative) for d, time, creative in AIRED[station] if d == day]


def _before() -> list[tuple[str, dict]]:
    out = [("Mon Oct 26 08:00", {"kind": "station", "station": s, "revision": 1, "tz": tz}) for s, tz in ZONES.items()]
    out += [("Mon Oct 26 08:00", _line(row)) for row in LINES]
    for d in _detections():
        out.append((d["at"], d))
    for station in ZONES:
        for i, day in enumerate(DAYS):
            spots, revision = _spots(station, day), 1
            if (station, day) == ("KVX4", THU):
                spots = [("15:40:20", HERO), ("20:40:15", HERO)]
            if (station, day) == ("WQZ7", FRI):
                spots = spots[:1]
            if (station, day) == ("KLO2", WED):
                revision = 2
            if (station, day) != ("KLO2", SUN):
                came = date.fromisoformat(day) + timedelta(days=1)
                out.append((f"{came:%a %b} {came.day} 11:{10 + i * 7}", _log(station, day, revision, *spots)))
    return out


BEFORE = _before()
SENT = "Tue Nov 3, 09:00"
_repeat = next(m for _, m in BEFORE if m["kind"] == "detection" and m["id"] == "d-122")
AFTER = [
    ("Tue Nov 3, 09:40", {**_repeat, "at": _repeat["at"].rstrip("Z")}),
    ("Tue Nov 3, 09:41", _repeat),
    ("Tue Nov 3, 11:20", _log("KVX4", THU, 2, ("15:40:20", HERO), ("22:40:15", HERO))),
    ("Tue Nov 3, 14:05", _line(LINES[0], 2, 780)),
    ("Wed Nov 4, 08:30", _log("WQZ7", FRI, 2, ("09:48:15", HERO), ("19:33:50", HERO))),
]
QUEUE = [
    {"received": "Wed Nov 4, 09:12", "message": _log("KLO2", WED, 1, ("22:18:00", HERO), ("23:12:30", HERO)),
     "hint": "An old file, sent late. Revision 2 of this log is already here."},
    {"received": "Wed Nov 4, 09:55", "message": _log("KLO2", SUN, 1, ("13:22:00", HERO)),
     "hint": "The log everybody is waiting for."},
    {"received": "Wed Nov 4, 10:02", "message": _log("KLO2", SUN, 1, ("13:22:00", HERO), ("16:48:30", HERO)),
     "hint": "The station changed the file but forgot to raise the revision number."},
    {"received": "Wed Nov 4, 11:47", "message": _log("KLO2", SUN, 2, ("13:22:00", HERO), ("16:48:30", HERO)),
     "hint": "The station sends it again, numbered properly."},
]
