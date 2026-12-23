"""Raw pings -> matched pings -> batch checks -> 15-minute segment speeds (pandas)."""
import numpy as np
import pandas as pd

from . import data

FIXES = {
    "none": "No fix",
    "local_time": "Read times as US Eastern local time",
    "kmh": "Convert speed from km/h to mph",
    "dedupe": "Drop rows that were sent twice",
    "accept_gap": "Publish anyway and record the gap",
}
MATCH_M = 25.0
MIN_VEHICLES = 3
KMH_PER_MPH = 1.609344
DUP_KEYS = ["batch_id", "device_id", "ts_raw", "lat", "lon"]


def _match(df: pd.DataFrame) -> pd.DataFrame:
    px = (df.lon.to_numpy() - data.ORIGIN[1]) * data.M_PER_DEG_LON
    py = (df.lat.to_numpy() - data.ORIGIN[0]) * data.M_PER_DEG_LAT
    dist = []
    for _, _, _, (ax, ay), (bx, by) in data.SEGMENTS:
        dx, dy = bx - ax, by - ay
        t = np.clip(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        dist.append(np.hypot(px - ax - t * dx, py - ay - t * dy))
    dist = np.vstack(dist)
    best = dist.argmin(axis=0)
    ids = np.array([s[0] for s in data.SEGMENTS])
    limits = np.array([s[2] for s in data.SEGMENTS])
    near = dist[best, np.arange(len(df))] <= MATCH_M
    return df.assign(segment_id=np.where(near, ids[best], None), limit_mph=np.where(near, limits[best], np.nan))


def clean(raw: pd.DataFrame, fixes: dict[str, str]) -> pd.DataFrame:
    fix = raw.batch_id.map(lambda b: fixes.get(b, "none"))
    df = raw.assign(fix=fix)
    df = df[~((df.fix == "dedupe") & df.duplicated(DUP_KEYS))].copy()
    zoned = df.ts_raw.str.endswith("Z")
    naive = pd.to_datetime(df.ts_raw.str.rstrip("Z"), format="%Y-%m-%dT%H:%M:%S")
    as_utc = naive.dt.tz_localize("UTC")
    as_local = naive.dt.tz_localize(data.TZ).dt.tz_convert("UTC")
    df["ts"] = as_utc.where(zoned | (df.fix != "local_time"), as_local).dt.tz_convert(data.TZ)
    df["mph"] = df.speed.where(df.fix != "kmh", df.speed / KMH_PER_MPH)
    return _match(df)


def check_batches(raw: pd.DataFrame, fixes: dict[str, str]) -> list[dict]:
    df = clean(raw, fixes)
    df["ratio"] = df.mph / df.limit_mph
    medians = df.groupby(["hour", "feed"]).ratio.median()
    out = []
    for (hour, feed), g in df.groupby(["hour", "feed"], sort=True):
        bid = data.batch_id(feed, hour)
        fix = fixes.get(bid, "none")
        in_hour = float(((g.ts.dt.date == data.DAY.date()) & (g.ts.dt.hour == hour)).mean())
        dup = float(g.duplicated(DUP_KEYS).mean())
        typical = medians.loc[hour].median()
        vs_others = float(medians.loc[(hour, feed)] / typical)
        on_road = float(g.segment_id.notna().mean())
        volume = len(g.drop_duplicates(DUP_KEYS)) / data.EXPECTED_ROWS
        checks = [
            ("time", "Times in the hour", f"{in_hour:.0%}", "98% or more", in_hour >= 0.98),
            ("duplicates", "Rows sent twice", f"{dup:.0%}", "2% or less", dup <= 0.02),
            ("units", "Speed units", f"{vs_others:.2f}x", "0.75x to 1.30x",
             0.75 <= vs_others <= 1.30),
            ("on_road", "Points on a road", f"{on_road:.0%}", "90% or more", on_road >= 0.90),
            ("volume", "Row count", f"{volume:.0%}", "60% or more", volume >= 0.60),
        ]
        failed = [c[0] for c in checks if not c[4]]
        if not failed:
            status = "published"
        elif failed == ["volume"] and fix == "accept_gap":
            status = "published with gap"
        else:
            status = "held"
        sample = raw[raw.batch_id == bid].head(3)
        out.append(
            {
                "id": bid,
                "feed": data.FEED_NAMES[feed],
                "hour": int(hour),
                "rows": int((raw.batch_id == bid).sum()),
                "status": status,
                "fix": fix,
                "checks": [dict(zip(("key", "label", "value", "rule", "ok"), c)) for c in checks],
                "sample": sample[["device_id", "ts_raw", "lat", "lon", "speed"]].to_dict("records"),
            }
        )
    return out


def segment_speeds(cleaned: pd.DataFrame, published: set[str]) -> list[dict]:
    df = cleaned[cleaned.batch_id.isin(published) & cleaned.segment_id.notna()]
    df = df[(df.ts.dt.date == data.DAY.date()) & df.ts.dt.hour.isin(data.HOURS)]
    df = df.drop_duplicates(DUP_KEYS)
    slot = df.ts.dt.strftime("%H:") + (df.ts.dt.minute // 15 * 15).map("{:02d}".format)
    got = df.assign(slot=slot).groupby(["segment_id", "slot"]).agg(
        mph=("mph", "median"), pings=("mph", "size"), vehicles=("device_id", "nunique")
    )
    cells = []
    for sid, name, limit, _, _ in data.SEGMENTS:
        for h in data.HOURS:
            for m in (0, 15, 30, 45):
                key = (sid, f"{h:02d}:{m:02d}")
                row = got.loc[key] if key in got.index else None
                vehicles = 0 if row is None else int(row.vehicles)
                enough = vehicles >= MIN_VEHICLES
                cells.append(
                    {
                        "segment_id": sid,
                        "segment": name,
                        "limit_mph": limit,
                        "slot": key[1],
                        "mph": round(float(row.mph), 1) if enough else None,
                        "vehicles": vehicles,
                        "state": "measured" if enough else ("too few vehicles" if vehicles else "no data"),
                    }
                )
    return cells


def run(raw: pd.DataFrame, fixes: dict[str, str]) -> dict:
    batches = check_batches(raw, fixes)
    published = {b["id"] for b in batches if b["status"] != "held"}
    cells = segment_speeds(clean(raw, fixes), published)
    unchecked = segment_speeds(clean(raw, {}), set(raw.batch_id))
    differ = 0
    for cell, other in zip(cells, unchecked):
        cell["unchecked_mph"] = other["mph"]
        if cell["mph"] is not None and other["mph"] is not None and abs(cell["mph"] - other["mph"]) >= 5:
            differ += 1
    return {
        "batches": batches,
        "cells": cells,
        "summary": {
            "batches": len(batches),
            "held": sum(b["status"] == "held" for b in batches),
            "measured": sum(c["state"] == "measured" for c in cells),
            "cells": len(cells),
            "off_without_checks": differ,
        },
    }
