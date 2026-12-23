"""Invented source files: six weeks of history, then one night with known faults."""
import datetime as dt
import random

CAMPAIGNS = [
    ("CMP-101", "Harbor Ridge Health", "Orthopedics", "Tampa"),
    ("CMP-102", "Harbor Ridge Health", "Cardiology", "Tampa"),
    ("CMP-201", "Blue Mesa Medical", "Oncology", "Phoenix"),
    ("CMP-202", "Blue Mesa Medical", "Women's Health", "Phoenix"),
    ("CMP-301", "Lakeview Partners", "Orthopedics", "Columbus"),
    ("CMP-302", "Lakeview Partners", "Primary Care", "Columbus"),
]
CHANNELS = ["Paid search", "Social", "Display"]
FIRST_WEEK = dt.date(2026, 3, 2)


def week(n: int) -> str:
    return (FIRST_WEEK + dt.timedelta(weeks=n)).isoformat()


def rows(n: int) -> tuple[list[tuple], list[tuple]]:
    rng = random.Random(100 + n)
    media, refs = [], []
    for i, (cid, *_rest) in enumerate(CAMPAIGNS):
        for channel in CHANNELS:
            spend = round(rng.uniform(900, 4200) + i * 150, 2)
            media.append((week(n), cid, channel, spend, int(spend / rng.uniform(2.1, 6.0)), False))
        refs.append((f"R-{n:02d}-{i}", week(n), cid, rng.randint(18, 70) + (25 if i % 2 == 0 else 0), False))
    return media, refs


def tonight(n: int) -> tuple[list[tuple], list[tuple], list[str]]:
    media, refs = rows(n)
    media.append((week(n), "CMP-999", "Social", 6400.00, 1200, False))
    refs.append(refs[0])
    extra_columns = ["patient_name"]
    return media, refs, extra_columns
