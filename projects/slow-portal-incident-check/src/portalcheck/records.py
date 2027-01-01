"""Made-up request records, the same every time for the same case.

A case says what was broken and when. Only this module reads that; the rules see records and
five-minute totals, never the case's description or its expected answer.
"""
import hashlib
import json
import math
import random
from dataclasses import dataclass
from importlib import resources
from typing import NamedTuple

from .services import CALLS, ENTRY, FAILED, SERVICES, is_bad

_cases = json.loads(resources.files(__package__).joinpath("cases.json").read_text())
HALFHOURS: dict = _cases["halfhours"]
SCORED: list = _cases["scored"]

HALF_HOUR = 1800
BUCKET = 300
BUCKETS_30D = 30 * 24 * 12
BUCKETS_NOW = HALF_HOUR // BUCKET
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class Record(NamedTuple):
    at: float  # seconds after the start of the half hour
    trace: int
    span: int
    parent: int  # 0 for the first request of a trace
    service: str
    status: int
    ms: int


@dataclass
class HalfHour:
    start_minute: int  # minute of the day
    records: list
    week_before: list
    history: dict  # service -> [(requests, bad)] per five minutes, oldest first, up to the half hour


def _pages(minute_of_day: int) -> int:
    """Portal pages in half an hour at this time of day."""
    hour = (minute_of_day // 60) % 24
    if 8 <= hour < 18:
        return 5400
    if 6 <= hour < 23:
        return 1600
    return 11


def _rates() -> dict:
    """Requests to each service per portal page."""
    rates = {ENTRY: 1.0}
    for caller in (ENTRY, "balances"):
        for name, share in CALLS[caller]:
            rates[name] = rates[caller] * share
    return rates


def _typical_ms(name: str) -> float:
    return SERVICES[name]["own_ms"] + sum(_typical_ms(child) * share for child, share in CALLS.get(name, []))


def _active(case: dict, name: str, minute: float) -> list:
    return [i for i in case["inject"] if i["service"] == name and i["from"] <= minute < i["to"]]


def _traffic(case: dict, start: int, rng: random.Random) -> list:
    forced = case.get("traces")
    pages = forced or _pages(start)
    out: list = []
    next_span = 0

    def call(name, at, trace, parent):
        nonlocal next_span
        next_span += 1
        span, slot = next_span, len(out)
        out.append(None)
        spec = SERVICES[name]
        own = spec["own_ms"] * (0.6 - math.log(1 - rng.random()) * 0.4)
        failed = rng.random() < spec["error"] and not forced
        for inj in _active(case, name, at / 60):
            if rng.random() < inj.get("slow", 0):
                own += inj["ms"] * (0.9 + 0.2 * rng.random())
            if rng.random() < inj.get("errors", 0):
                failed = True
        ms, status, below = own, 500 if failed else 200, False
        for child, share in CALLS.get(name, []):
            if forced or rng.random() < share:
                child_ms, child_status = call(child, at + ms / 1000, trace, span)
                ms += child_ms
                below = below or child_status >= FAILED
        if below:
            status = 503
        wait = spec["wait_ms"]
        if wait and ms > wait:
            ms, status = wait, FAILED
        out[slot] = Record(round(at, 3), trace, span, parent, name, status, int(ms))
        return ms, status

    for n in range(pages):
        at = (n + rng.random() * 0.8) * HALF_HOUR / pages
        call(ENTRY, at, n + 1, 0)
    for inj in case["inject"]:
        if "exact" in inj:
            _fail_exactly(out, inj["service"], inj["exact"])
    return out


def _fail_exactly(out: list, name: str, count: int) -> None:
    """Fail this many requests, spread out and ending with the last one; callers fail with them."""
    mine = [i for i, r in enumerate(out) if r.service == name]
    step = max(1, len(mine) // count)
    chosen = mine[::-1][::step][:count]
    by_span = {r.span: i for i, r in enumerate(out)}
    for i in chosen:
        out[i] = out[i]._replace(status=500)
        parent = out[i].parent
        while parent:
            j = by_span[parent]
            out[j] = out[j]._replace(status=503)
            parent = out[j].parent


def _bad_share(case: dict, name: str, minute: float) -> tuple:
    """For the history totals: share of requests that are bad, and share a caller sees fail."""
    spec = SERVICES[name]
    fails, slow = spec["error"], 0.0
    for inj in _active(case, name, minute):
        fails += inj.get("errors", 0)
        if inj.get("slow"):
            took = inj["ms"] + _typical_ms(name)
            if spec["wait_ms"] and took > spec["wait_ms"]:
                fails += inj["slow"]
            elif took > spec["limit_ms"]:
                slow += inj["slow"]
    good_so_far = 1 - min(fails, 1.0)
    for child, share in CALLS.get(name, []):
        good_so_far *= 1 - share * _bad_share(case, child, minute)[1]
    fails = 1 - good_so_far
    return min(fails + slow * (1 - fails), 1.0), fails


def _history(case: dict, start: int, rng: random.Random) -> dict:
    rates = _rates()
    out = {name: [] for name in SERVICES}
    quiet = {name: _bad_share({"inject": []}, name, 0)[0] for name in SERVICES}
    earliest = min((i["from"] for i in case["inject"] if "exact" not in i), default=0)
    latest = max((i["to"] for i in case["inject"] if "exact" not in i), default=0)
    for k in range(BUCKETS_30D - BUCKETS_NOW):
        minute = -(BUCKETS_30D - BUCKETS_NOW - k) * BUCKET // 60
        pages = _pages(start + minute) / 6
        touched = earliest < 0 and earliest <= minute + 2.5 < latest
        for name in SERVICES:
            wobble = 0.9 + 0.2 * rng.random()
            total = int(pages * rates[name] * wobble + rng.random())
            share = _bad_share(case, name, minute + 2.5)[0] if touched else quiet[name]
            out[name].append((total, min(total, int(total * share + rng.random()))))
    return out


def start_minute(case: dict) -> int:
    hours, minutes = case["start"].split()[1].split(":")
    return int(hours) * 60 + int(minutes)


def build(case: dict) -> HalfHour:
    made_from = json.dumps([case["start"], case["inject"], case.get("traces")], sort_keys=True)
    seed = int.from_bytes(hashlib.sha256(made_from.encode()).digest()[:8], "big")
    start = start_minute(case)
    records = _traffic(case, start, random.Random(seed))
    week_before = _traffic({**case, "inject": []}, start, random.Random(seed + 1))
    history = _history(case, start, random.Random(seed + 2))
    for name in SERVICES:
        for bucket in range(BUCKETS_NOW):
            mine = [r for r in records if r.service == name and min(int(r.at // BUCKET), 5) == bucket]
            history[name].append((len(mine), sum(is_bad(name, r.status, r.ms) for r in mine)))
    return HalfHour(start, records, week_before, history)


def clock(data_start: int, seconds: float) -> str:
    total = data_start * 60 + seconds
    return f"{int(total // 3600) % 24:02d}:{int(total // 60) % 60:02d}:{total % 60:06.3f}"


def line(start: int, record: Record) -> str:
    return (f"{clock(start, record.at)} trace={record.trace:05d} span={record.span} parent={record.parent} "
            f"service={record.service} status={record.status} ms={record.ms}")
