"""Working-hours arithmetic on hours since Monday 2026-11-02 00:00 UTC. December offsets are fixed (US standard time, UK GMT)."""

from __future__ import annotations

import math
from datetime import datetime, timedelta

EPOCH = datetime(2026, 11, 2)
WEEK = 168
ZONES = {"PT": -8, "ET": -5, "UK": 0}
ZONE_LABEL = {"PT": "US Pacific", "ET": "US Eastern", "UK": "UK"}
START, END = 9, 18
NOW = 6 * WEEK + 9


def iso(t: float) -> str:
    return (EPOCH + timedelta(hours=t)).strftime("%Y-%m-%d %H:%M UTC")


def local_hour(t: float, zone: str) -> float:
    return (t + ZONES[zone]) % 24


def in_hours(t: float, zone: str) -> bool:
    lt = t + ZONES[zone]
    day = math.floor(lt / 24)
    return day % 7 < 5 and START <= lt - day * 24 < END


def next_open(t: float, zone: str) -> float:
    off = ZONES[zone]
    lt = t + off
    day = math.floor(lt / 24)
    hr = lt - day * 24
    if day % 7 < 5 and START <= hr < END:
        return t
    if day % 7 < 5 and hr < START:
        return day * 24 + START - off
    day += 1
    while day % 7 >= 5:
        day += 1
    return day * 24 + START - off


def add_working(t: float, hours: float, zone: str) -> float:
    off = ZONES[zone]
    t = next_open(t, zone)
    while hours > 0:
        lt = t + off
        day = math.floor(lt / 24)
        room = day * 24 + END - lt
        if hours <= room:
            return t + hours
        hours -= room
        t = next_open(t + room, zone)
    return t


def next_window(t: float, windows: tuple[tuple[int, int], ...]) -> float:
    """First release window (weekday, utc hour) at or after t."""
    base = math.floor(t / WEEK) * WEEK
    options = sorted(base + k * WEEK + wd * 24 + hr for k in (0, 1) for wd, hr in windows)
    return next(w for w in options if w >= t)
