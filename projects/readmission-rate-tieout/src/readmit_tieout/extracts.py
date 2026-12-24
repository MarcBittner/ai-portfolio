"""The same stay by stay comparison for two extracts the reader pastes, where only the columns are known."""

import csv
import io
import math
from collections import Counter, defaultdict
from datetime import datetime

from .store import Refused

SAMPLE_SOURCE = """PAT_ENC_CSN_ID,ARRIVAL_TIME,ED_DISPOSITION,ED_MINUTES
810001,2026-10-03 08:10,Discharge,142
810002,2026-10-03 09:25,Admit,388
810003,2026-10-03 11:40,Discharge,96
810004,2026-10-03 13:05,,61
810005,2026-10-03 15:30,Discharge,205
810006,2026-10-03 18:45,,44
810007,2026-10-03 21:15,Admit,412
810008,2026-10-03 22:50,Discharge,170
"""
SAMPLE_REPORT = """PAT_ENC_CSN_ID,ARRIVAL_TIME,ED_DISPOSITION,ED_MINUTES,NURSE
810001,2026-10-03 08:10,Discharge,142,RN 04
810002,2026-10-03 09:25,Admit,388,RN 02
810002,2026-10-03 09:25,Admit,388,RN 07
810003,2026-10-03 11:40,Discharge,96,RN 04
810005,2026-10-03 15:30,Discharge,205,RN 01
810007,2026-10-03 21:15,Admit,412,RN 02
810007,2026-10-03 21:15,Admit,412,RN 09
810008,2026-10-03 22:50,Discharge,170,RN 01
"""
SHOWN = 200
US_TIMES = ("%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y")


def _read(text, side):
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise Refused(f"The {side} extract is empty.")
    head = text.splitlines()[0]
    split = max(",\t;|", key=head.count)
    reader = csv.reader(io.StringIO(text), delimiter=split)
    try:
        names = [c.strip().upper() for c in next(reader)]
        repeated = [n for n, k in Counter(names).items() if k > 1]
        if repeated:
            raise Refused(f"The {side} extract has the column {repeated[0]} twice.")
        rows = []
        for cells in reader:
            if not cells:
                continue
            if len(cells) != len(names):
                raise Refused(
                    f"In the {side} extract, line {reader.line_num} has a different number of values "
                    f"({len(cells)}) than the header ({len(names)})."
                )
            rows.append(dict(zip(names, (c.strip() for c in cells), strict=True)))
    except csv.Error as e:
        raise Refused(f"The {side} extract cannot be read: {e}.") from None
    if not rows:
        raise Refused(f"The {side} extract has a header and no rows.")
    return names, rows


def _number(text):
    try:
        n = float(text.replace(",", ""))
    except ValueError:
        return None
    return n if math.isfinite(n) and abs(n) < 1e15 else None


def _time(text):
    if "/" in text:
        for form in US_TIMES:
            try:
                return datetime.strptime(text, form)
            except ValueError:
                pass
        return None
    try:
        return datetime.fromisoformat(text).replace(tzinfo=None) if len(text) >= 10 else None
    except ValueError:
        return None


def _same(a, b):
    if a == b:
        return True
    x, y = _number(a), _number(b)
    if x is not None and y is not None:
        return x == y
    t, u = _time(a), _time(b)
    return t is not None and t == u


def _tidy(n):
    return int(n) if n == int(n) else round(n, 4)


def _shared_value(odd, matched, columns, word):
    """Columns where every odd row holds one value that no matched row holds."""
    if len(odd) < 2 or not matched:
        return []
    clues = []
    for c in columns:
        values = {r[c] for r in odd}
        if len(values) == 1 and values.isdisjoint({r[c] for r in matched}):
            value = values.pop()
            said = "is empty" if value == "" else f"is {value}"
            clues.append(f"{c} {said} on all {len(odd)} {word} rows and on no matched row.")
    return clues


def _difference(column, pairs):
    n = len(pairs)
    times = [(_time(a), _time(b)) for a, b in pairs]
    if all(a and b for a, b in times):
        shifts = {(b - a).total_seconds() / 3600 for a, b in times}
        if len(shifts) == 1:
            h = shifts.pop()
            zone = " Check the time zone." if abs(h) <= 14 and h == int(h) else ""
            hours = "hour" if abs(h) == 1 else "hours"
            word = "later" if h > 0 else "earlier"
            return f"{column} is {_tidy(abs(h))} {hours} {word} in the dashboard on all {n} rows that differ.{zone}"
        if shifts <= {5, 6} or shifts <= {4, 5} or shifts <= {6, 7} or shifts <= {7, 8}:
            low, high = sorted(int(s) for s in shifts)
            return f"{column} is {low} or {high} hours later in the dashboard: UTC against a local time with daylight saving."
    return f"{column} differs on {n} matched {'row' if n == 1 else 'rows'}."


def compare(source_text: str, report_text: str, key: str | None, value: str | None) -> dict:
    s_names, source = _read(source_text, "source")
    r_names, report = _read(report_text, "dashboard")
    common = [c for c in s_names if c in r_names]
    if not common:
        raise Refused("The two extracts have no column in common.")
    key = key.strip().upper() if key and key.strip() else None
    value = value.strip().upper() if value and value.strip() else None
    for c in (key, value):
        if c and c not in common:
            raise Refused(f"The column {c} is not in both extracts. In both: {', '.join(common)}.")
    if not key:
        unique = [c for c in common if len({r[c] for r in source}) == len(source)]
        key = (unique or common)[0]
    by_key = {}
    for r in source:
        if r[key] in by_key:
            raise Refused(
                f"The source repeats {key} {r[key]}. Choose a key that is unique in the source, one row per stay."
            )
        by_key[r[key]] = r

    def amount(r):
        if not value or r[value] == "":
            return 0
        n = _number(r[value])
        if n is None:
            raise Refused(f"{value} must be a number to be added up. Found {r[value][:40]!r}.")
        return n

    copies = defaultdict(list)
    for r in report:
        copies[r[key]].append(r)
    first = {k: rows[0] for k, rows in copies.items()}
    repeated = {k: rows for k, rows in copies.items() if len(rows) > 1}
    missing = [r for k, r in by_key.items() if k not in first]
    extra = [r for k, r in first.items() if k not in by_key]
    matched = [(by_key[k], r) for k, r in first.items() if k in by_key]
    others = [c for c in common if c != key]
    differing = {c: [(a[c], b[c]) for a, b in matched if not _same(a[c], b[c])] for c in others}
    different = [a[key] for a, b in matched if any(not _same(a[c], b[c]) for c in others)]

    groups = []

    def add(kind, title, keys, rows, effect, clues):
        if keys:
            shown = {"keys": keys[:SHOWN], "stays": len(keys), "rows": rows, "effect": _tidy(effect)}
            groups.append({"id": kind, "title": title, "clues": clues} | shown)

    again = [r for rows in repeated.values() for r in rows[1:]]
    changing = [c for c in r_names if repeated and all(len({r[c] for r in rows}) > 1 for rows in repeated.values())]
    clue = [f"{c} changes between the copies, so look at the join that brings it in." for c in changing]
    add(
        "repeated",
        "Repeated in the dashboard",
        list(repeated),
        -len(again),
        -sum(map(amount, again)),
        clue or (["The copies are the same in every column."] if repeated else []),
    )
    add(
        "missing",
        "In the source, not in the dashboard",
        [r[key] for r in missing],
        len(missing),
        sum(map(amount, missing)),
        _shared_value(missing, [a for a, _ in matched], others, "missing"),
    )
    add(
        "extra",
        "In the dashboard, not in the source",
        [r[key] for r in extra],
        -len(extra),
        -sum(map(amount, extra)),
        _shared_value(extra, [b for _, b in matched], [c for c in r_names if c != key], "extra"),
    )
    add(
        "different",
        "In both, with different values",
        different,
        0,
        sum(amount(a) - amount(b) for a, b in matched),
        [_difference(c, pairs) for c, pairs in differing.items() if pairs],
    )
    return {
        "key": key,
        "value": value,
        "columns": common,
        "source_rows": len(source),
        "report_rows": len(report),
        "source_sum": _tidy(sum(map(amount, source))) if value else None,
        "report_sum": _tidy(sum(map(amount, report))) if value else None,
        "tied": not groups,
        "groups": groups,
    }
