"""Synthetic missions, antennas and visibility passes. Times are minutes after 00:00 UTC on one planning day."""

RATE_MBPS = {"X": 150, "S": 4}

# Fixed demo keys for fictional tenants; they protect nothing.
MISSIONS = {
    "aurora": {"name": "Mission Aurora (weather imaging)", "key": "demo-key-aurora", "satellites": ["AUR-1", "AUR-2"]},
    "basalt": {"name": "Mission Basalt (radar survey)", "key": "demo-key-basalt", "satellites": ["BAS-1"]},
}


def _p(pid, sat, antenna, band, start, minutes):
    return {"id": pid, "satellite": sat, "antenna": antenna, "band": band, "start": start, "end": start + minutes}


PASSES = [
    _p("P01", "AUR-2", "north-1", "X", 95, 8),
    _p("P02", "BAS-1", "north-1", "X", 99, 9),
    _p("P03", "AUR-2", "polar-2", "X", 190, 6),
    _p("P04", "AUR-1", "south-1", "S", 205, 11),
    _p("P05", "AUR-2", "south-1", "S", 260, 10),
    _p("P06", "BAS-1", "polar-2", "X", 300, 8),
    _p("P07", "AUR-2", "north-1", "X", 385, 9),
    _p("P08", "AUR-1", "north-1", "X", 430, 7),
    _p("P09", "BAS-1", "south-1", "S", 470, 12),
    _p("P10", "AUR-2", "polar-2", "X", 560, 7),
    _p("P11", "BAS-1", "north-1", "X", 650, 8),
    _p("P12", "AUR-1", "polar-2", "X", 700, 9),
]


def capacity_gb(p: dict) -> float:
    return round(RATE_MBPS[p["band"]] * (p["end"] - p["start"]) * 60 / 8 / 1000, 3)


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"
