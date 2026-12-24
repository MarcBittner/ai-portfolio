"""A quarter of one-minute metrics and the incidents that happened in it."""
import csv
import io
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np

MAX_CSV = 2_000_000
MAX_SPAN = 100 * 1440
MAX_SERIES = 200
MAX_CELLS = 1_000_000  # series times minutes: what an upload costs in memory, however few rows it has
MAX_VALUE = 1e15


class DataError(ValueError):
    pass


@dataclass
class Series:
    metric: str
    tags: dict
    values: np.ndarray
    kind: str = "gauge"  # or "count"


@dataclass
class Incident:
    id: str
    service: str
    start: int  # minutes from the start of the data set
    end: int
    reported_by: str
    reported: int
    summary: str


@dataclass
class Dataset:
    start: datetime
    minutes: int
    series: list[Series]
    incidents: list[Incident] = field(default_factory=list)

    @property
    def days(self) -> float:
        return self.minutes / 1440

    def clock(self, minute: int) -> datetime:
        return self.start + timedelta(minutes=int(minute))


def _time(text: str, where: str) -> datetime:
    try:
        t = datetime.fromisoformat(text.strip())
    except ValueError:
        raise DataError(f"{where}: '{text[:40]}' is not a time such as 2026-07-06 13:05") from None
    # One clock for everything: the tool counts nights in local time and cannot guess an offset.
    if t.tzinfo:
        raise DataError(f"{where}: write local time without an offset")
    return t.replace(second=0, microsecond=0)


def _rows(text: str, name: str, columns: list[str]):
    if len(text) > MAX_CSV:
        raise DataError(f"{name}: larger than {MAX_CSV // 1_000_000} MB")
    reader = csv.DictReader(io.StringIO(text.strip()))
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise DataError(f"{name}: the first line must name the column {', '.join(missing)}")
    try:
        for n, row in enumerate(reader, 2):
            if any(row[c] is None for c in columns):
                raise DataError(f"{name} line {n}: too few columns")
            yield n, row
    except csv.Error as e:
        raise DataError(f"{name}: {e}") from None


def read_csv(metrics: str, incidents: str) -> Dataset:
    """metrics: time,metric,tags,value[,kind] with tags as service:api|site:a, one row a minute.
    incidents: id,service,start,end,reported_by,reported_at,summary"""
    points, kinds = {}, {}
    lo = hi = None
    for n, row in _rows(metrics, "metrics", ["time", "metric", "tags", "value"]):
        t = _time(row["time"], f"metrics line {n}")
        try:
            value = float(row["value"])
        except ValueError:
            raise DataError(f"metrics line {n}: '{row['value'][:40]}' is not a number") from None
        if not math.isfinite(value):
            raise DataError(f"metrics line {n}: leave a missing minute out instead of writing {row['value']}")
        if abs(value) > MAX_VALUE:
            raise DataError(f"metrics line {n}: {value:g} is too large")
        tags = tuple(sorted(p.strip() for p in row["tags"].split("|") if p.strip()))
        if any(":" not in p for p in tags):
            raise DataError(f"metrics line {n}: tags are written service:api|site:a")
        key = (row["metric"].strip(), tags)
        points.setdefault(key, {})[t] = value
        if len(points) > MAX_SERIES:
            raise DataError(f"metrics: more than {MAX_SERIES} series")
        kinds[key[0]] = "count" if (row.get("kind") or "").strip() == "count" else "gauge"
        lo, hi = min(lo or t, t), max(hi or t, t)
    if not points:
        raise DataError("metrics: no rows")
    minutes = int((hi - lo).total_seconds() // 60) + 1
    if minutes > MAX_SPAN:
        raise DataError("metrics: the data covers more than 100 days")
    if minutes * len(points) > MAX_CELLS:
        raise DataError(f"metrics: {len(points)} series over {minutes:,} minutes is too much. Write one row a minute, and "
                        "send fewer series or a shorter time")
    series = []
    for (metric, tags), values in points.items():
        line = np.full(minutes, np.nan, dtype=np.float32)
        for t, v in values.items():
            line[int((t - lo).total_seconds() // 60)] = v
        series.append(Series(metric, dict(p.split(":", 1) for p in tags), line, kinds[metric]))
    found = []
    for n, row in _rows(incidents, "incidents", ["id", "service", "start", "end", "reported_by", "reported_at"]):
        where = f"incidents line {n}"
        at = [int((_time(row[c], where) - lo).total_seconds() // 60) for c in ("start", "end", "reported_at")]
        if not 0 <= at[0] < at[1]:
            raise DataError(f"{where}: the incident must start inside the metrics and end after it starts")
        if at[1] > minutes:
            raise DataError(f"{where}: the metrics stop before the incident ends")
        if at[2] < at[0]:
            raise DataError(f"{where}: the incident was reported before it started")
        if any(i.id == row["id"].strip() for i in found):
            raise DataError(f"{where}: the id {row['id'].strip()} is used twice")
        found.append(Incident(row["id"].strip(), row["service"].strip(), at[0], at[1], row["reported_by"].strip(),
                              at[2], (row.get("summary") or "").strip()))
        if len(found) > 200:
            raise DataError("incidents: more than 200 rows")
    return Dataset(lo, minutes, series, found)
