"""Reads the client's four files. A bad row is refused with its line, because a skipped row would hide a gap."""
import csv
import io
import itertools
import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MAX_CHARS = 600_000
MAX_FUND_DAYS = 2_500
MAX_CLASSES = 40
# Class names end up inside the generated SQL, so quotes and backslashes are kept out at the door.
SAFE_NAME = re.compile(r"[A-Za-z0-9 &/().,+%-]{1,60}")


class InputError(ValueError):
    """Something the reader typed or pasted cannot be used. The message is shown on the page."""


@dataclass
class ClientHistory:
    nav: list[tuple]
    benchmark: list[tuple]
    distributions: list[tuple]
    errors: list[tuple]
    warnings: list[str] = field(default_factory=list)


def _day(text: str, where: str) -> date:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", text):
        raise InputError(f"{where}: '{text[:20]}' is not a date like YYYY-MM-DD.")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise InputError(f"{where}: '{text}' is not a date on the calendar (YYYY-MM-DD).") from None


def _positive(text: str, where: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise InputError(f"{where}: '{text[:20]}' is not a number.") from None
    if not math.isfinite(value):
        raise InputError(f"{where}: '{text[:20]}' is not a number.")
    if not 0 < value < 1e12:
        raise InputError(f"{where}: the value must be above zero.")
    return value


def _name(text: str, where: str) -> str:
    if not SAFE_NAME.fullmatch(text):
        raise InputError(f"{where}: '{text[:20]}' is empty, too long or has characters that are not allowed in a name.")
    return text


def _rows(text: str, label: str, columns: list[str], required: bool):
    if len(text) > MAX_CHARS:
        raise InputError(f"{label} is too large for this demo. The limit is {MAX_CHARS:,} characters.")
    text = text.lstrip("\ufeff")
    if not text.strip():
        if required:
            raise InputError(f"{label} is empty.")
        return
    reader = csv.reader(io.StringIO(text), strict=True)
    seen: dict[tuple, int] = {}
    order: list[int] = []
    try:
        for row in reader:
            if not any(c.strip() for c in row):
                continue
            where = f"{label}, line {reader.line_num}"
            cells = [c.strip() for c in row]
            if not order:
                head = [c.lower() for c in cells]
                if any(c not in head for c in columns):
                    raise InputError(f"{label} needs the columns {', '.join(columns)}.")
                order = [head.index(c) for c in columns]
                continue
            if len(cells) <= max(order):
                raise InputError(f"{where}: a column is missing.")
            values = [cells[i] for i in order]
            day, fund = _day(values[0], where), _name(values[1], where)
            if (day, fund) in seen:
                raise InputError(f"{where}: {fund} on {day} is there twice, first on line {seen[day, fund]}. "
                                 "Remove one, or the join would count the fund twice.")
            seen[day, fund] = reader.line_num
            yield where, day, fund, values[2:]
    except csv.Error as e:
        raise InputError(f"{label}, line {reader.line_num}: {e}.") from None
    if required and not seen:
        raise InputError(f"{label} is empty.")


def load_history(nav: str, benchmark: str, distributions: str, errors: str) -> ClientHistory:
    nav_rows, classes, first_day = [], {}, {}
    for where, day, fund, (asset_class, value) in _rows(
            nav, "NAV file", ["nav_date", "fund", "asset_class", "nav_per_share"], True):
        _name(asset_class, where)
        if classes.setdefault(fund, asset_class) != asset_class:
            raise InputError(f"{where}: {fund} changes asset class from {classes[fund]} to {asset_class}.")
        first_day[fund] = min(day, first_day.get(fund, day))
        nav_rows.append((day, fund, asset_class, _positive(value, where)))
    days = sorted({r[0] for r in nav_rows})
    if len(days) < 2:
        raise InputError("NAV file: a move needs at least two days.")
    if len(days) * len(classes) > MAX_FUND_DAYS:
        raise InputError(f"NAV file is too large for this demo. The limit is {MAX_FUND_DAYS:,} fund-days.")
    if len(set(classes.values())) > MAX_CLASSES:
        raise InputError(f"NAV file has too many asset classes for this demo. The limit is {MAX_CLASSES} asset classes.")

    known = set(days)
    bench_rows = [(day, fund, _positive(v[0], where)) for where, day, fund, v in _rows(
        benchmark, "Benchmark file", ["nav_date", "fund", "benchmark_level"], True)]
    dist_rows = []
    for where, day, fund, v in _rows(distributions, "Distribution file", ["ex_date", "fund", "amount_per_share"], False):
        if fund not in classes or day not in known:
            raise InputError(f"{where}: {fund} on {day} is not in the NAV file, so the amount would be lost.")
        dist_rows.append((day, fund, _positive(v[0], where)))
    error_rows = []
    for where, day, fund, (corrected, cause) in _rows(
            errors, "Error log", ["nav_date", "fund", "corrected_nav", "cause"], False):
        if fund not in classes or day not in known or day < first_day[fund]:
            raise InputError(f"{where}: {fund} on {day} is not in the NAV file.")
        if day == first_day[fund]:
            raise InputError(f"{where}: {day} is the first day of {fund}, so there is no move to test.")
        error_rows.append((day, fund, _positive(corrected, where) if corrected else None, cause[:200]))

    warnings = []
    gaps = [d for a, b in itertools.pairwise(days) for d in (a + timedelta(n) for n in range(1, min((b - a).days, 15)))
            if d.weekday() < 5]
    if gaps:
        shown = ", ".join(str(d) for d in gaps[:5]) + (" and more" if len(gaps) > 5 else "")
        warnings.append(f"No fund has a NAV on these weekdays: {shown}. If they were not holidays, a whole file is "
                        "missing and this replay cannot see it.")
    strangers = sorted({f for _, f, _ in bench_rows} - set(classes))
    if strangers:
        warnings.append(f"The benchmark file has funds that the NAV file does not: {', '.join(strangers[:5])}.")
    return ClientHistory(nav_rows, bench_rows, dist_rows, error_rows, warnings)
