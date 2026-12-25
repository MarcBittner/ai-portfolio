"""Read a visitor's file of scored cases. Every refusal names the line and what to change."""
import csv
import io
from datetime import date

import numpy as np

from .monitor import Log

MAX_ROWS = 80_000
MAX_SEGMENTS = 12


def _day(text, line, column):
    try:
        return date.fromisoformat(text).toordinal()
    except ValueError:
        raise ValueError(f"Line {line}: {column} is \"{text[:30]}\". Write dates as 2026-04-27.") from None


def parse(text, window):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        head = [h.strip().lower() for h in next(reader, [])]
    except csv.Error as e:
        raise ValueError(f"The first line is not readable as CSV ({e}).") from None
    missing = [c for c in ("case_date", "score", "outcome_date") if c not in head]
    if missing:
        raise ValueError(f"The first line must name the columns. Missing: {', '.join(missing)}.")
    if len(set(head)) != len(head):
        raise ValueError("Two columns have the same name.")
    at = {h: i for i, h in enumerate(head)}
    extra = [h for h in head if h.startswith("x_")]
    day, score, delay, segment, x, late, last = [], [], [], [], [], 0, 0
    try:
        for row in reader:
            line = reader.line_num
            if not any(c.strip() for c in row):
                continue
            if len(row) != len(head):
                raise ValueError(f"Line {line}: {len(row)} values, but the first line names {len(head)} columns.")
            if len(day) >= MAX_ROWS:
                raise ValueError(f"The file has more than {MAX_ROWS:,} cases. Send a shorter period.")
            row = [c.strip() for c in row]
            day.append(_day(row[at["case_date"]], line, "case_date"))
            try:
                p = float(row[at["score"]])
            except ValueError:
                p = -1.0
            if not 0 <= p <= 1:
                raise ValueError(f"Line {line}: score is \"{row[at['score']][:30]}\". It must be a chance from 0 to 1.")
            score.append(p)
            filed = row[at["outcome_date"]]
            d = _day(filed, line, "outcome_date") - day[-1] if filed else -1
            if filed and d < 0:
                raise ValueError(f"Line {line}: the outcome is dated before the case.")
            last = max(last, day[-1] + max(d, 0))
            if d > window:
                d, late = -1, late + 1
            delay.append(d)
            segment.append(row[at["segment"]] or "(blank)" if "segment" in at else "All cases")
            try:
                x.append([float(row[at[c]]) if row[at[c]] else np.nan for c in extra])
            except ValueError:
                raise ValueError(f"Line {line}: columns that start with x_ must hold numbers.") from None
    except csv.Error as e:
        raise ValueError(f"Line {reader.line_num}: this is not readable as CSV ({e}).") from None
    if not day:
        raise ValueError("The file has a first line but no cases.")
    names = sorted(set(segment))
    if len(names) > MAX_SEGMENTS:
        raise ValueError(f"The segment column has {len(names)} different values. Use at most {MAX_SEGMENTS}.")
    notes = []
    if late:
        notes.append(f"{late} outcomes came more than {window} days after the case and count as no outcome.")
    x = np.array(x, dtype=float).reshape(len(day), len(extra))
    if not np.isfinite(x[~np.isnan(x)]).all():
        raise ValueError("Columns that start with x_ must hold finite numbers.")
    gaps = int(np.isnan(x).sum())
    if gaps:
        for j in range(x.shape[1]):
            hole = np.isnan(x[:, j])
            x[hole, j] = np.median(x[~hole, j]) if (~hole).any() else 0
        notes.append(f"{gaps} empty x_ values were filled with the middle value of their column.")
    index = {n: i for i, n in enumerate(names)}
    return Log(day=np.array(day), score=np.clip(np.array(score), 1e-4, 1 - 1e-4), delay=np.array(delay),
               segment=np.array([index[s] for s in segment]), names=names, x=x,
               features=[c[2:] for c in extra], finished_through=last), notes
