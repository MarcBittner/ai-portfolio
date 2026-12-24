"""What a delivered file must look like. Nothing reaches the plan that has not passed here."""

import csv
import datetime as dt
import difflib
import io
import statistics
from decimal import Decimal, InvalidOperation

from . import data

MAX_BYTES = 1_000_000
MAX_ROWS = 20_000
COLUMNS = {
    "page_views": ["event_id", "visitor_id", "article_id", "event_time"],
    "ad_revenue": ["network", "day", "revenue"],
}
KEYS = {"page_views": 1, "ad_revenue": 2}


class DeskError(Exception):
    """A message for the reader."""


def read(kind: str, text: str, unit: str, usual: dict[str, list[float]]) -> tuple[list[tuple], dict]:
    """Returns the clean rows and the report on the file. usual holds the loaded revenue by network."""
    if kind not in COLUMNS:
        raise DeskError("Choose page views or ad revenue.")
    if "\0" in text:
        raise DeskError("This is not a readable CSV file.")
    if not text.strip():
        raise DeskError("The file is empty.")
    if len(text.encode()) > MAX_BYTES:
        raise DeskError("The file is larger than 1 MB. Send it in parts.")
    findings, aside, repeated = [], [], 0
    rows: dict[tuple, tuple] = {}
    wanted = COLUMNS[kind]
    try:
        reader = csv.reader(io.StringIO(text.strip("\ufeff\n\r ")), strict=True)
        head = [h.strip().lower() for h in next(reader)]
        missing = [c for c in wanted if c not in head]
        twice = [c for c in wanted if head.count(c) > 1]
        extra = [h for h in head if h not in wanted]
        if missing:
            findings.append({"code": "COLUMN_MISSING", "hold": True, "text": _missing(missing, extra)})
            return [], _report(findings, aside, repeated, 0)
        if twice:
            text_ = f"The header names {_list(twice)} more than once. Which column is right?"
            findings.append({"code": "COLUMN_TWICE", "hold": True, "text": text_})
            return [], _report(findings, aside, repeated, 0)
        if extra:
            text_ = f"The contract does not have {_list(extra)}. The values are not loaded into the warehouse."
            findings.append({"code": "COLUMN_NOT_LOADED", "hold": False, "text": text_})
        at = [head.index(c) for c in wanted]
        conflicts = set()
        count = 0
        for line in reader:
            if not any(c.strip() for c in line):
                continue
            count += 1
            if count > MAX_ROWS:
                raise DeskError(f"The file has more than {MAX_ROWS:,} rows. Send it in parts.")
            values = [line[i].strip() if i < len(line) else "" for i in at]
            row, problem = _row(kind, values, unit)
            if problem:
                aside.append({"line": reader.line_num, "code": problem[0], "text": problem[1]})
                continue
            key = row[: KEYS[kind]]
            if key not in rows:
                rows[key] = row
            elif rows[key] == row:
                repeated += 1
            else:
                conflicts.add(key)
    except (csv.Error, StopIteration):
        raise DeskError("This is not a readable CSV file.") from None
    if not count:
        raise DeskError("The file has a header and no rows.")
    if conflicts:
        example = " ".join(str(c) for c in min(conflicts))
        many = "1 ID comes" if len(conflicts) == 1 else f"{len(conflicts):,} IDs come"
        text_ = f"{many} with two different contents, for example {example}. Which one is right?"
        findings.append({"code": "ID_CONFLICT", "hold": True, "text": text_})
    if kind == "ad_revenue":
        findings += _scale(rows.values(), usual)
    return list(rows.values()), _report(findings, aside, repeated, count)


def _report(findings, aside, repeated, count) -> dict:
    return {
        "held": any(f["hold"] for f in findings),
        "findings": findings,
        "set_aside": aside,
        "repeated": repeated,
        "rows": count,
        "new": 0,
        "changed": 0,
        "known": 0,
    }


def _list(names: list[str]) -> str:
    return ", ".join(n[:30] or "(no name)" for n in names[:5])


def _missing(missing: list[str], extra: list[str]) -> str:
    one = len(missing) == 1
    text = f"The column{'' if one else 's'} {_list(missing)} {'is' if one else 'are'} missing."
    if not one:
        return text + " Is the right content chosen, and are the values separated by commas?"
    near = difflib.get_close_matches(missing[0], extra, 1, 0.3)
    return text + (f" Was it renamed to {near[0][:30]}? Ask the sender before you change the contract." if near else "")


def _row(kind: str, values: list[str], unit: str) -> tuple[tuple, tuple[str, str] | None]:
    if not all(values):
        return (), ("VALUE_MISSING", "A value is empty.")
    if max(map(len, values)) > 64:
        return (), ("VALUE_TOO_LONG", "A value is longer than 64 characters.")
    if kind == "page_views":
        event, visitor, article, when = values
        if article not in {a for a, _, _ in data.articles()}:
            return (), ("ARTICLE_UNKNOWN", f"There is no article {article}.")
        try:
            moment = dt.datetime.fromisoformat(when)
            if moment.tzinfo:
                moment = moment.astimezone(dt.UTC).replace(tzinfo=None)
        except (ValueError, OverflowError):
            return (), ("TIME_UNREADABLE", f"{when} is not a time like 2026-09-18 21:04:00.")
        moment = moment.replace(microsecond=0)
        if not data.FIRST <= moment.date() <= data.LAST:
            return (), ("OUTSIDE_WINDOW", f"The warehouse holds {data.FIRST} to {data.LAST}.")
        return (event, visitor, article, str(moment)), None
    network, day, amount = values
    if network not in data.NETWORKS:
        return (), ("NETWORK_UNKNOWN", f"There is no contract with {network}.")
    try:
        parsed = dt.date.fromisoformat(day)
    except ValueError:
        return (), ("DAY_UNREADABLE", f"{day} is not a day like 2026-09-18.")
    if not data.FIRST <= parsed <= data.LAST:
        return (), ("OUTSIDE_WINDOW", f"The warehouse holds {data.FIRST} to {data.LAST}.")
    try:
        value = Decimal(amount)
        if not value.is_finite() or abs(value) >= 10**10:
            raise InvalidOperation
        value = (value / 100 if unit == "cents" else value).quantize(Decimal("0.01"))
    except InvalidOperation:
        return (), ("AMOUNT_UNREADABLE", f"{amount} is not an amount like 612.40.")
    if value < 0:
        return (), ("AMOUNT_NEGATIVE", "Revenue is below zero. A correction must carry the new full amount of the day.")
    return (network, str(parsed), float(value)), None


def _scale(rows, usual: dict[str, list[float]]) -> list[dict]:
    """An export that changes its unit is still a valid file, so only the past can show it."""
    out = []
    for network in sorted({r[0] for r in rows}):
        new = statistics.median(r[2] for r in rows if r[0] == network)
        old = statistics.median(usual.get(network) or [new])
        if old > 0 and new / old > 20:
            text = (
                f"{network} usually earns about ${old:,.0f} a day. This file says ${new:,.0f}, "
                f"{new / old:,.0f} times as much."
            )
            cents = 60 < new / old < 170
            code = "LOOKS_LIKE_CENTS" if cents else "FAR_ABOVE_USUAL"
            out.append({"code": code, "hold": True, "text": text + (" The amounts look like cents." if cents else "")})
        elif new > 0 and old / new > 20:
            text = f"{network} usually earns about ${old:,.0f} a day. This file says ${new:,.2f}."
            out.append({"code": "FAR_BELOW_USUAL", "hold": True, "text": text})
    return out
