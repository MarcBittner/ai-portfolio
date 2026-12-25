"""Reads one message from a station, a detector or the order system, or says why it cannot be used."""
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

DAY = 86400
DAY_STARTS = 6 * 3600  # A broadcast day runs from 06:00 to 06:00, written 06:00 to 29:59.
MAX_ROWS = 300


class Bad(ValueError):
    pass


@dataclass(frozen=True)
class Message:
    kind: str
    key: str
    revision: int
    station: str
    body: dict
    hash: str


def clock(seconds: int) -> str:
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def short_day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a %b} {d.day}"


def _text(raw: dict, name: str, most: int = 40) -> str:
    v = raw.get(name)
    if not isinstance(v, str) or not v.strip() or len(v) > most or not v.isprintable():
        raise Bad(f"{name}: needs a short text")
    return v.strip()


def _whole(raw: dict, name: str, low: int, high: int) -> int:
    v = raw.get(name)
    if type(v) is not int or not low <= v <= high:
        raise Bad(f"{name}: needs a whole number from {low} to {high}")
    return v


def _date(raw: dict, name: str) -> str:
    v = raw.get(name)
    if not isinstance(v, str) or not re.fullmatch(r"20\d\d-\d\d-\d\d", v):
        raise Bad(f"{name}: needs a date like 2026-10-29")
    try:
        return date.fromisoformat(v).isoformat()
    except ValueError:
        raise Bad(f"{name}: there is no {v}") from None


def _time(v: object, end: bool = False) -> int:
    m = re.fullmatch(r"(\d\d):([0-5]\d)(?::([0-5]\d))?", v) if isinstance(v, str) else None
    if not m:
        raise Bad(f"{str(v)[:20]}: needs a time like 18:12 or 25:30:05")
    s = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3] or 0)
    if s < DAY_STARTS:
        s += DAY
    if s > 30 * 3600 or (s == 30 * 3600 and not end):
        raise Bad(f"{v}: the broadcast day ends at 30:00")
    return s


def _station(raw: dict) -> tuple[str, dict]:
    tz = _text(raw, "tz")
    try:
        ZoneInfo(tz)
    except (ValueError, KeyError, OSError):
        raise Bad(f"tz: {tz} is not a time zone like America/Chicago") from None
    return raw["station"].strip(), {"tz": tz}


def _line(raw: dict) -> tuple[str, dict]:
    first, last = _date(raw, "first"), _date(raw, "last")
    start, end = _time(raw.get("from")), _time(raw.get("to"), end=True)
    if first > last or start >= end:
        raise Bad("the start has to be before the end")
    if (date.fromisoformat(last) - date.fromisoformat(first)).days > 30:
        raise Bad("first and last: at most 31 days for one line")
    rate = raw.get("rate")
    try:
        cents = Decimal(str(rate)) * 100 if type(rate) in (int, float) else Decimal("NaN")
        if not 0 <= cents <= 10**9 or cents != cents.to_integral_value():
            raise InvalidOperation
    except InvalidOperation:
        raise Bad("rate: needs dollars and at most two decimals") from None
    name = _text(raw, "name") if raw.get("name") else ""
    return _text(raw, "line"), {"creative": _text(raw, "creative"), "first": first, "last": last, "from": start, "to": end,
                                "cents": int(cents), "spots": _whole(raw, "spots", 0, 500), "name": name}


def _log(raw: dict) -> tuple[str, dict]:
    rows = raw.get("spots")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise Bad(f"spots: needs a list of at most {MAX_ROWS} pairs of time and creative")
    spots = []
    for r in rows:
        if not isinstance(r, list) or len(r) != 2:
            raise Bad("spots: each one is a pair of time and creative")
        spots.append([_time(r[0]), _text({"creative": r[1]}, "creative")])
    day = _date(raw, "date")
    return f"{raw['station'].strip()} {day}", {"date": day, "spots": sorted(spots)}


def _detection(raw: dict) -> tuple[str, dict]:
    at = raw.get("at")
    try:
        when = datetime.fromisoformat(at)
    except (TypeError, ValueError):
        raise Bad("at: needs a time like 2026-10-29T22:12:00Z") from None
    if when.tzinfo is None:
        raise Bad("at: has no time zone, so the airing cannot be placed")
    if not 2000 < when.year < 2100:
        raise Bad("at: the year is out of range")
    at = when.astimezone(UTC).replace(microsecond=0)
    return _text(raw, "id"), {"at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "creative": _text(raw, "creative")}


READERS = {"station": _station, "line": _line, "log": _log, "detection": _detection}


def parse(raw: dict | str) -> Message:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError):
            raise Bad("not JSON") from None
    if not isinstance(raw, dict):
        raise Bad("needs one JSON object per line")
    kind = raw.get("kind")
    if not isinstance(kind, str) or kind not in READERS:
        raise Bad("kind: needs station, line, log or detection")
    station = _text(raw, "station", 20)
    # A detector sends each detection once and never revises it.
    revision = 1 if kind == "detection" else _whole(raw, "revision", 1, 10_000)
    key, body = READERS[kind](raw)
    whole = json.dumps([kind, key, revision, station, body], sort_keys=True)
    return Message(kind, key, revision, station, body, hashlib.sha256(whole.encode()).hexdigest())


def local(at: str, tz: str) -> tuple[str, int, int]:
    """UTC to (broadcast date, seconds on the broadcast clock, seconds since 1970)."""
    utc = datetime.fromisoformat(at)
    wall = utc.astimezone(ZoneInfo(tz))
    seconds, day = wall.hour * 3600 + wall.minute * 60 + wall.second, wall.date()
    if seconds < DAY_STARTS:
        seconds, day = seconds + DAY, day - timedelta(days=1)
    return day.isoformat(), seconds, int(utc.timestamp())
