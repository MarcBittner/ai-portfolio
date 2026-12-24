"""Reads the hourly lines of the edge agent and says which hours were really watched."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

ENOUGH_FRAMES = 0.8
CLOCK_LIMIT_MS = 5000
MAX_LINES = 30_000
MAX_SITES = 400

NUMBERS = {  # field: (lowest, highest)
    "cams": (1, 2000), "fps_want": (0.1, 240), "fps_got": (0, 240), "changed_pct": (0, 100), "events": (0, 1e7), "rejected": (0, 1e7),
    "queued": (0, 1e9), "buffer_gb": (0, 1e6), "buffer_max_gb": (0.1, 1e6), "clock_ms": (-1e12, 1e12), "cert_days": (-5000, 5000), "gpu_c": (-60, 200),
}


class ReaderError(ValueError):
    """The reader's input is at fault; the text is shown as it is."""


@dataclass
class Row:
    hour: int
    agent: str
    values: dict[str, float]

    def __getitem__(self, name: str) -> float:
        return self.values[name]


@dataclass
class Site:
    name: str
    customer: str
    region: str
    cams: int
    rows: list[Row] = field(default_factory=list)
    hours: int = 0
    silent: int = 0
    watched: float = 0.0

    @property
    def last(self) -> Row:
        return self.rows[-1]


@dataclass
class Log:
    start: datetime
    end: datetime  # first hour after the last line; the plan starts here
    sites: dict[str, Site]
    lines: int


def watching(row: Row) -> float:
    """Share of the hour in which a person in front of a camera would have been seen and reported."""
    if row["changed_pct"] == 0:
        return 0.0
    if row["buffer_gb"] >= row["buffer_max_gb"]:
        return 0.0
    if abs(row["clock_ms"]) > CLOCK_LIMIT_MS and row["rejected"] >= row["events"]:
        return 0.0
    share = row["fps_got"] / row["fps_want"]
    return 1.0 if share >= ENOUGH_FRAMES else share


def read_log(text: str) -> Log:
    parsed: list[tuple[datetime, str, str, str, Row]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        if len(parsed) >= MAX_LINES:
            raise ReaderError(f"At most {MAX_LINES:,} lines. Send the last week only.")
        try:
            item = json.loads(raw)
        except ValueError:
            raise ReaderError(f"Line {number} is not JSON.") from None
        if not isinstance(item, dict):
            raise ReaderError(f"Line {number} is not a JSON object.")
        for name in ("site", "customer", "region", "agent", "ts"):
            if not isinstance(item.get(name), str) or not item[name].strip():
                raise ReaderError(f"Line {number}: {name} is missing.")
            if len(item[name]) > 60:
                raise ReaderError(f"Line {number}: {name} is longer than 60 characters.")
        try:
            ts = datetime.fromisoformat(item["ts"].replace("Z", "+00:00"))
            ts = (ts if ts.tzinfo else ts.replace(tzinfo=UTC)).astimezone(UTC)
        except (ValueError, OverflowError):
            raise ReaderError(f"Line {number}: ts is not a time like 2026-11-30T08:00:00Z.") from None
        values = {}
        for name, (low, high) in NUMBERS.items():
            value = item.get(name)
            if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value) or not low <= value <= high:
                raise ReaderError(f"Line {number}: {name} has to be a number from {low:g} to {high:g}.")
            values[name] = float(value)
        parsed.append((ts.replace(minute=0, second=0, microsecond=0), item["site"].strip(), item["customer"].strip(), item["region"].strip(),
                       Row(0, item["agent"].strip(), values)))
    if not parsed:
        raise ReaderError("Paste at least one line of the agent's log.")
    start, last = min(p[0] for p in parsed), max(p[0] for p in parsed)
    if last - start > timedelta(days=31):
        raise ReaderError("The log covers more than 31 days. Send the last week only.")
    sites: dict[str, Site] = {}
    for ts, name, customer, region, row in sorted(parsed, key=lambda p: p[0]):
        row.hour = int((ts - start).total_seconds() // 3600)
        site = sites.setdefault(name, Site(name, customer, region, int(row["cams"])))
        if site.rows and site.last.hour == row.hour:
            site.rows[-1] = row  # the agent repeats a line after a lost answer
        else:
            site.rows.append(row)
        site.customer, site.region, site.cams = customer, region, int(row["cams"])
    if len(sites) > MAX_SITES:
        raise ReaderError(f"At most {MAX_SITES} sites.")
    end = int((last - start).total_seconds() // 3600) + 1
    for site in sites.values():
        # A site that joined during the week is counted from its first line.
        site.hours = end - site.rows[0].hour
        site.silent = site.hours - len(site.rows)
        site.watched = sum(watching(r) for r in site.rows) / site.hours
    return Log(start, last + timedelta(hours=1), sites, len(parsed))
