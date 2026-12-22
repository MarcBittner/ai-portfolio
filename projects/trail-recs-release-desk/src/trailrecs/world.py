"""Invented trails, members, weekly snow lines and what members did with each recommendation."""

import math
import random

REGIONS = ["North Range", "Coast", "Basin"]
WEEKS = ["Oct 5", "Oct 12", "Oct 19", "Oct 26", "Nov 2", "Nov 9", "Nov 16"]
BASE_WEEKS = 4
# feet; above this the trail is snowed in
SNOW_LINE = {"Oct 5": 12000, "Oct 12": 12000, "Oct 19": 11500, "Oct 26": 11500, "Nov 2": 5200, "Nov 9": 4800,
             "Nov 16": 4600}
KM_WEEK = "Nov 9"

_FIRST = ["Alder", "Basalt", "Cedar", "Dry Fork", "Elk", "Fern", "Granite", "Hollow", "Iron", "Juniper", "Kestrel",
          "Larch", "Mica", "Nettle", "Otter", "Pine"]
_LAST = ["Ridge", "Creek Loop", "Lake Trail", "Overlook"]


def trails() -> list[tuple]:
    r = random.Random(11)
    out = []
    for i in range(60):
        name = f"{_FIRST[i % 16]} {_LAST[(i // 16 + i) % 4]}"
        high = r.randint(1200, 9800)
        distance = round(r.uniform(1.5, 11.0), 1)
        gain = int(min(high * 0.6, distance * r.uniform(80, 420)))
        out.append((i + 1, name, REGIONS[i % 3], distance, gain, high, r.random() < 0.65))
    return out


def members() -> list[tuple]:
    r = random.Random(12)
    return [(i + 1, REGIONS[i % 3], round(r.uniform(2.0, 9.0), 1), r.randint(300, 2600), r.random() < 0.3,
             "new" if r.random() < 0.25 else "returning") for i in range(900)]


def week_events(week: str) -> list[tuple]:
    """(week, event_id, member_id, trail_id, hiked, distance) for one week of recommendations."""
    r = random.Random(100 + WEEKS.index(week))
    by_region = {reg: [t for t in TRAILS if t[2] == reg] for reg in REGIONS}
    out = []
    for m in MEMBERS:
        for n, t in enumerate(r.sample(by_region[m[1]], 6)):
            z = (1.1 - 0.55 * abs(t[3] - m[2]) - 0.7 * abs(t[4] - m[3]) / 1000 + 0.17 * t[5] / 1000
                 - 1.5 * max(t[5] - SNOW_LINE[week], 0) / 1000 - (2.5 if m[4] and not t[6] else 0.0))
            hiked = int(r.random() < 1 / (1 + math.exp(-z)))
            out.append((week, WEEKS.index(week) * 100000 + m[0] * 10 + n, m[0], t[0], hiked, t[3]))
    return out


TRAILS = trails()
MEMBERS = members()
