"""What the desk can see. The finder, the forecast and the repair check take only these types."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

HOURS_PER_DAY = 24
LIST = "tracked"

# key, name on the page, unit, has a limit (the value is then a percentage of that limit)
MEASURES: list[tuple[str, str, str, bool]] = [
    ("cpu", "processor use", "% of limit", True),
    ("memory", "memory use", "% of limit", True),
    ("swap", "spill to disk", "% of limit", True),
    ("disk", "disk fill", "% of limit", True),
    (LIST, "list of open connections", "% of limit", True),
    ("open_files", "open files", "% of limit", True),
    ("processes", "running programs", "% of limit", True),
    ("disk_wait", "disk wait", "ms", False),
    ("net_in", "traffic in", "Mbit/s", False),
    ("net_out", "traffic out", "Mbit/s", False),
    ("new_connections", "new connections", "per second", False),
    ("resends", "packets sent again", "%", False),
]
KEYS = [m[0] for m in MEASURES]
LIMITED = [i for i, m in enumerate(MEASURES) if m[3]]
NAMES = {m[0]: m[1] for m in MEASURES}

CLOUDEVENT_REQUIRED = ("specversion", "id", "source", "type")


class BadEvent(ValueError):
    pass


def check_event(event: dict) -> dict:
    """The four required context attributes of CloudEvents 1.0, then what this desk needs on top."""
    for name in CLOUDEVENT_REQUIRED:
        if not isinstance(event.get(name), str) or not event[name]:
            raise BadEvent(f"change event without '{name}'")
    if event["specversion"] != "1.0":
        raise BadEvent("only CloudEvents specversion 1.0 is read")
    data = event.get("data")
    if not event.get("subject") or not event.get("time") or not isinstance(data, dict) or not data.get("change"):
        raise BadEvent("change event needs subject, time and data.change")
    return event


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text)


def iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class Change:
    change: str
    title: str
    by: str
    customer: str
    time: datetime


@dataclass(frozen=True)
class Ticket:
    customer: str
    opened: datetime
    what: str
    text: str


@dataclass
class Observed:
    start: datetime
    now: datetime
    customers: list[str]
    names: dict[str, str]
    tickets: list[Ticket]
    events: list[dict]
    # [customer, measure, hour since start]
    values: np.ndarray
    list_limit: int  # the configured size of the list, readable on each server

    def hour(self, moment: datetime) -> int:
        return int((moment - self.start) / timedelta(hours=1))

    def at(self, hour: int) -> datetime:
        return self.start + timedelta(hours=hour)

    def row(self, customer: str) -> int:
        return self.customers.index(customer)

    def series(self, customer: str, key: str) -> np.ndarray:
        return self.values[self.row(customer), KEYS.index(key)]

    def changes(self) -> list[Change]:
        out = []
        for raw in self.events:
            e = check_event(raw)
            d = e["data"]
            out.append(Change(d["change"], d.get("title", d["change"]), d.get("by", ""), e["subject"],
                              parse_time(e["time"])))
        return sorted(out, key=lambda c: (c.time, c.change, c.customer))
