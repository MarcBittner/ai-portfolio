"""Cash-out history: reading it, counting shared phones as of each moment, and linking accounts into groups."""
import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from zlib import crc32

import numpy as np

DAY = 86_400.0
EPOCH = datetime(2000, 1, 1)
MAX_ROWS = 20_000
OUTCOMES = {"real": 0, "fraud": 1, "unknown": -1}
NAME = re.compile(r"[A-Za-z0-9 ._:-]{1,40}")
PARTNER = re.compile(r"[A-Za-z0-9 _-]{1,24}")


@dataclass
class Row:
    cashout_id: str
    requested_at: datetime
    account_id: str
    device_id: str
    network_id: str
    payout_id: str
    partner: str
    amount: float
    account_age_days: float
    minutes_to_complete: float
    offer_share: float
    emulator: bool
    vpn: bool
    stopped_by: str  # the rule that applied when it happened; empty if none did
    outcome: str  # known only for cash-outs that were paid, including those let through to measure a rule


COLUMNS = [f.name for f in fields(Row)]


class DataError(ValueError):
    pass


def seconds(at: datetime) -> float:
    return (at - EPOCH).total_seconds()


@dataclass
class Frame:
    rows: list[Row]
    columns: dict[str, np.ndarray]
    at: np.ndarray
    outcome: np.ndarray
    group: np.ndarray
    judged: np.ndarray  # the reversal window has closed
    weight: np.ndarray  # how many cash-outs this known outcome speaks for
    blind: np.ndarray  # judged, but nothing like it was ever let through
    weeks: float
    days: int

    def __len__(self):
        return len(self.rows)

    def signal(self, name: str) -> np.ndarray:
        return self.columns[name]


def running_distinct(keys: list[str], values: list[str]) -> np.ndarray:
    """Distinct values seen with this key so far. Later rows never change an earlier count."""
    seen = defaultdict(set)
    counts = np.empty(len(keys))
    for i, (key, value) in enumerate(zip(keys, values, strict=True)):
        seen[key].add(value)
        counts[i] = len(seen[key])
    return counts


def link(rows: list[Row]) -> np.ndarray:
    """Accounts that share a phone or a payout handle, directly or through others, form one group."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in rows:
        account = find("a:" + r.account_id)
        for other in ("d:" + r.device_id, "p:" + r.payout_id):
            parent[find(other)] = account
    names: dict[str, int] = {}
    return np.array([names.setdefault(find("a:" + r.account_id), len(names)) for r in rows], dtype=np.int64)


def build(rows: list[Row], window_days: int) -> Frame:
    rows = sorted(rows, key=lambda r: (r.requested_at, r.cashout_id))
    devices = [r.device_id for r in rows]
    columns = {
        "accounts_on_device": running_distinct(devices, [r.account_id for r in rows]),
        "networks_on_device": running_distinct(devices, [r.network_id for r in rows]),
        "accounts_on_payout": running_distinct([r.payout_id for r in rows], [r.account_id for r in rows]),
        **{name: np.array([getattr(r, name) for r in rows], dtype=float)
           for name in ("amount", "account_age_days", "minutes_to_complete", "offer_share")},
        "emulator": np.array([r.emulator for r in rows], dtype=bool),
        "vpn": np.array([r.vpn for r in rows], dtype=bool),
        "partner": np.array([r.partner for r in rows]),
    }
    at = np.array([seconds(r.requested_at) for r in rows])
    outcome = np.array([OUTCOMES[r.outcome] for r in rows], dtype=np.int8)
    first = np.floor(at[0] / DAY)
    days = int(np.floor(at[-1] / DAY) + 1 - window_days - first)
    judged = at < (first + days) * DAY
    weight, blind = known_weights(np.array([r.stopped_by for r in rows]), outcome, judged)
    return Frame(rows, columns, at, outcome, link(rows), judged, weight, blind, max(days, 0) / 7, days)


def known_weights(stopped_by, outcome, judged):
    """Refused cash-outs have no outcome, so the few let through on purpose stand in for the rest of that rule."""
    weight, blind = np.zeros(len(outcome)), np.zeros(len(outcome), dtype=bool)
    for stratum in np.unique(stopped_by):
        inside = judged & (stopped_by == stratum)
        known = inside & (outcome >= 0)
        if known.any():
            weight[known] = inside.sum() / known.sum()
        else:
            blind |= inside
    return weight, blind


def half(frame: Frame, which: int) -> np.ndarray:
    """Split whole groups in two by a stable hash, so a ring is never on both sides."""
    side: dict[int, int] = {}
    for r, g in zip(frame.rows, frame.group, strict=True):
        side.setdefault(int(g), crc32(r.account_id.encode()) & 1)
    return np.array([side[int(g)] == which for g in frame.group])


def _flag(text: str) -> bool:
    low = text.lower()
    if low in ("yes", "true", "1"):
        return True
    if low in ("no", "false", "0"):
        return False
    raise ValueError("must be yes or no")


def _number(text: str, low: float, high: float) -> float:
    try:
        value = float(text)
    except ValueError:
        raise ValueError("must be a number") from None
    if not low <= value <= high:
        raise ValueError(f"must be from {low:g} to {high:g}")
    return value


def _text(text: str, pattern=NAME) -> str:
    if not pattern.fullmatch(text):
        raise ValueError("must be letters, digits, spaces or - and not longer than the limit")
    return text


def _choice(text: str) -> str:
    low = text.lower() or "unknown"
    if low not in OUTCOMES:
        raise ValueError("must be fraud, real or unknown")
    return low


def _when(text: str) -> datetime:
    try:
        at = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("must be a date and time such as 2026-11-02T14:30") from None
    if not 2000 <= at.year <= 2100:
        raise ValueError("must be between the years 2000 and 2100")
    return at.replace(tzinfo=None) - (at.utcoffset() or timedelta(0))


READERS = {
    "requested_at": _when, "partner": lambda t: _text(t, PARTNER), "amount": lambda t: _number(t, 0, 10_000),
    "account_age_days": lambda t: _number(t, 0, 10_000), "minutes_to_complete": lambda t: _number(t, 0, 100_000),
    "offer_share": lambda t: _number(t, 0, 100), "emulator": _flag, "vpn": _flag, "outcome": _choice,
    "stopped_by": lambda t: _text(t) if t else "",
}


def read_csv(text: str) -> list[Row]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise DataError(f"Missing columns: {', '.join(missing)}")
    rows, problems, ids = [], [], set()
    try:
        for line, raw in enumerate(reader, start=2):
            if len(rows) >= MAX_ROWS:
                raise DataError(f"More than {MAX_ROWS:,} rows. Send a shorter period.")
            values = {}
            for column in COLUMNS:
                try:
                    values[column] = READERS.get(column, _text)((raw[column] or "").strip())
                except ValueError as error:
                    problems.append(f"line {line}, {column}: {error}")
            if values.get("cashout_id") in ids:
                problems.append(f"line {line}, cashout_id: used twice")
            ids.add(values.get("cashout_id"))
            if len(problems) >= 5:
                break
            if len(values) == len(COLUMNS):
                rows.append(Row(**values))
    except csv.Error as error:
        raise DataError(f"This is not a readable CSV file: {error}") from None
    if problems:
        raise DataError("Fix these and try again: " + "; ".join(problems[:5]))
    if not rows:
        raise DataError("The file has a header but no cash-outs")
    return rows


def write_csv(rows: list[Row]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for r in rows:
        writer.writerow([r.cashout_id, r.requested_at.isoformat(timespec="minutes"), r.account_id, r.device_id,
                         r.network_id, r.payout_id, r.partner, f"{r.amount:g}", f"{r.account_age_days:g}",
                         f"{r.minutes_to_complete:g}", f"{r.offer_share:g}", "yes" if r.emulator else "no",
                         "yes" if r.vpn else "no", r.stopped_by, r.outcome])
    return out.getvalue()
