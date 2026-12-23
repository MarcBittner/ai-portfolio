"""Invented road segments and GPS pings for one morning. Seeded, so every visitor sees the same feeds."""
import random
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

TZ = ZoneInfo("America/New_York")
DAY = datetime(2026, 10, 6, tzinfo=TZ)
HOURS = (7, 8, 9)
FEEDS = ("fleet", "phone", "car")
FEED_NAMES = {"fleet": "Fleet telematics", "phone": "Phone app", "car": "Connected car"}
EXPECTED_ROWS = 600
ORIGIN = (30.2500, -81.6000)
M_PER_DEG_LAT = 111_320.0
M_PER_DEG_LON = 96_160.0

# id, name, speed limit mph, start and end in metres east and north of ORIGIN
SEGMENTS = [
    ("s01", "Bay St west", 35, (0, 0), (600, 0)),
    ("s02", "Bay St east", 35, (600, 0), (1200, 0)),
    ("s03", "Oak Ave west", 30, (0, 400), (600, 400)),
    ("s04", "Oak Ave east", 30, (600, 400), (1200, 400)),
    ("s05", "River Pkwy west", 45, (0, 800), (600, 800)),
    ("s06", "River Pkwy east", 45, (600, 800), (1200, 800)),
    ("s07", "1st St south", 25, (0, 0), (0, 400)),
    ("s08", "1st St north", 25, (0, 400), (0, 800)),
    ("s09", "Depot Rd south", 35, (600, 0), (600, 400)),
    ("s10", "Depot Rd north", 35, (600, 400), (600, 800)),
    ("s11", "Mill St south", 30, (1200, 0), (1200, 400)),
    ("s12", "Mill St north", 30, (1200, 400), (1200, 800)),
]


def lonlat(x: float, y: float) -> tuple[float, float]:
    return round(ORIGIN[1] + x / M_PER_DEG_LON, 6), round(ORIGIN[0] + y / M_PER_DEG_LAT, 6)


def segments_geojson() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": i, "name": n, "limit_mph": lim},
                "geometry": {"type": "LineString", "coordinates": [list(lonlat(*a)), list(lonlat(*b))]},
            }
            for i, n, lim, a, b in SEGMENTS
        ],
    }


def batch_id(feed: str, hour: int) -> str:
    return f"{feed}-{hour:02d}"


def _batch(feed: str, hour: int) -> list[dict]:
    rng = random.Random(f"{feed}:{hour}")
    trips = 24 if (feed, hour) == ("car", 9) else 120
    rows = []
    for trip in range(trips):
        _, _, limit, (ax, ay), (bx, by) = SEGMENTS[trip % len(SEGMENTS)]
        load = 0.55 if hour == 8 else 0.8
        speed = limit * load * rng.uniform(0.88, 1.12)
        start = rng.uniform(0, 3500)
        frac = rng.uniform(0.05, 0.4)
        for k in range(5):
            t = DAY + timedelta(hours=hour, seconds=int(start + 5 * k))
            f = min(frac + 0.12 * k, 0.98)
            x = ax + (bx - ax) * f + rng.gauss(0, 4)
            y = ay + (by - ay) * f + rng.gauss(0, 4)
            if rng.random() < 0.02:
                x, y = x + 200, y + 190
            lon, lat = lonlat(x, y)
            rows.append(
                {
                    "batch_id": batch_id(feed, hour),
                    "feed": feed,
                    "hour": hour,
                    "device_id": f"{feed}-{hour}-{trip:03d}",
                    "ts_raw": t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "lat": lat,
                    "lon": lon,
                    "speed": round(max(speed + rng.gauss(0, 1.5), 0), 1),
                }
            )
            if (feed, hour) == ("phone", 8):
                rows[-1]["ts_raw"] = t.strftime("%Y-%m-%dT%H:%M:%S")
            if (feed, hour) == ("car", 7):
                rows[-1]["speed"] = round(rows[-1]["speed"] * 1.609344, 1)
    if (feed, hour) == ("fleet", 9):
        rows += [dict(r) for r in rows[:150]]
    return rows


def raw_pings() -> pd.DataFrame:
    return pd.DataFrame([r for h in HOURS for f in FEEDS for r in _batch(f, h)])
