"""300 made-up pairs of records. The generator writes down what it did to each pair.

It knows nothing about the rules: the truth of a pair follows from how the pair was made.
"""

import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .records import Record

LOCAL = ZoneInfo("America/New_York")
SEED = 7
SETTING_PAIRS = 200

SAME, TWO, NEWER, DISAGREE = "same reading", "two readings", "newer version", "disagreement"


@dataclass(frozen=True)
class Pair:
    first: Record  # arrival order: first, then second
    second: Record
    truth: str
    made: str  # what the generator did, in words


def local(t: datetime) -> str:
    return t.isoformat()


def utc(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _values(r: random.Random) -> tuple[int, int]:
    systolic = r.randrange(112, 166, 2)
    return systolic, r.randrange(70, min(systolic - 30, 100), 2)


def _moment(r: random.Random, evening: bool = False) -> datetime:
    day = datetime(2026, 1, 5, tzinfo=LOCAL) + timedelta(days=r.randrange(340))
    hour = r.randrange(19, 23) if evening else r.randrange(8, 17)
    return day.replace(hour=hour, minute=r.randrange(0, 50))


def _kpa(mm: float) -> float:
    return round(mm / 7.50062, 1)


def _make(kind: str, r: random.Random, n: int) -> Pair:
    t = _moment(r, evening=kind == "utc_next_day")
    s, d = _values(r)
    ours = Record("practice", f"P{n}", local(t), s, d)
    copy = Record("outside", f"X{n}", utc(t), s, d)
    home = Record("home", f"H{n}", local(t), s, d, setting="home")

    # The same reading, written down twice.
    if kind == "copy":
        return Pair(ours, replace(copy, taken=local(t)), SAME, "outside record copies the practice reading")
    if kind == "utc":
        return Pair(ours, copy, SAME, "outside record gives the time in UTC")
    if kind == "utc_next_day":
        return Pair(ours, copy, SAME, "evening reading, in UTC it falls on the next day")
    if kind == "kpa":
        other = replace(copy, systolic=_kpa(s), diastolic=_kpa(d), unit="kPa")
        return Pair(ours, other, SAME, "outside record in kilopascal")
    if kind == "rounded_by_one":
        other = replace(copy, systolic=s + r.choice((-1, 1)), diastolic=d + r.choice((0, 1)))
        return Pair(ours, other, SAME, "outside record rounds by one")
    if kind == "rounded_to_five":
        other = replace(copy, systolic=5 * round((s + 2) / 5), diastolic=5 * round((d + 2) / 5))
        return Pair(ours, other, SAME, "outside record typed to the nearest five")
    if kind == "clock_drift":
        other = replace(copy, taken=utc(t + timedelta(minutes=r.choice((1, 2)))))
        return Pair(ours, other, SAME, "outside clock off by one or two minutes")
    if kind == "day_only":
        return Pair(ours, replace(copy, taken=t.date().isoformat()), SAME, "outside record has the day only")
    if kind == "sent_twice":
        return Pair(copy, replace(copy, number=f"X{n}-again"), SAME, "outside record received twice, two numbers")

    # Two true readings.
    if kind == "five_apart":
        s2, d2 = s - r.choice((8, 10, 12)), d - r.choice((2, 4, 6))
        later = replace(ours, number=f"P{n}b", taken=local(t + timedelta(minutes=5)), systolic=s2, diastolic=d2)
        return Pair(ours, later, TWO, "second reading five minutes later at the visit")
    if kind == "cuff_repeat":
        later = replace(home, number=f"H{n}b", taken=local(t + timedelta(minutes=1)), systolic=s - 6, diastolic=d - 2)
        return Pair(home, later, TWO, "home cuff repeats after one minute")
    if kind == "equal_other_day":
        later = replace(ours, number=f"P{n}b", taken=local(t + timedelta(days=r.randrange(1, 40))))
        return Pair(ours, later, TWO, "same numbers again on another day")
    if kind == "other_source_later":
        later = replace(home, taken=local(t + timedelta(minutes=r.randrange(20, 200))), systolic=s - 8)
        return Pair(ours, later, TWO, "home reading later the same day")
    if kind == "before_the_visit":
        early = replace(home, taken=local(t - timedelta(minutes=2)), systolic=s + r.choice((9, 14)), diastolic=d + 5)
        return Pair(early, ours, TWO, "home reading two minutes before the practice's own")

    # Versions of one record.
    fixed = replace(ours, version=2, status="corrected", systolic=s + 10)
    if kind == "corrected":
        return Pair(ours, fixed, NEWER, "practice corrects its record")
    if kind == "corrected_first":
        return Pair(fixed, ours, NEWER, "the correction arrives before the first version")
    if kind == "withdrawn":
        gone = replace(ours, version=2, status="entered-in-error")
        return Pair(ours, gone, NEWER, "record withdrawn as entered in error")

    # Real disagreements: one reading, two different numbers.
    wrong = r.choice((-1, 1)) * r.choice((10, 20, 30))
    if kind == "wrong_digit":
        return Pair(ours, replace(copy, systolic=s + 54), DISAGREE, "outside record has a wrong digit")
    if kind == "wrong_value":
        return Pair(ours, replace(copy, systolic=s + wrong), DISAGREE, "outside record has another upper number")
    if kind == "exchanged":
        return Pair(ours, replace(copy, systolic=d, diastolic=s), DISAGREE, "upper and lower number exchanged")
    if kind == "small_difference":
        return Pair(ours, replace(copy, diastolic=d + r.choice((-4, 4))), DISAGREE, "lower number differs by four")
    if kind == "day_only_differs":
        other = replace(copy, taken=t.date().isoformat(), systolic=s + wrong)
        return Pair(ours, other, DISAGREE, "day only, and another number")
    if kind == "wrong_time_and_value":
        other = replace(copy, taken=utc(t + timedelta(minutes=r.randrange(15, 46))), systolic=s + wrong)
        return Pair(ours, other, DISAGREE, "outside record has the time of its own note, and another number")
    raise ValueError(kind)


# How often each kind occurs among the 300. The mix is our own choice, not a measured one.
MIX = {
    "copy": 24, "utc": 40, "utc_next_day": 10, "kpa": 14, "rounded_by_one": 16, "rounded_to_five": 6,
    "clock_drift": 14, "day_only": 10, "sent_twice": 14,
    "five_apart": 24, "cuff_repeat": 14, "equal_other_day": 16, "other_source_later": 16, "before_the_visit": 4,
    "corrected": 10, "corrected_first": 6, "withdrawn": 6,
    "wrong_digit": 12, "wrong_value": 18, "exchanged": 8, "small_difference": 8, "day_only_differs": 4,
    "wrong_time_and_value": 6,
}  # fmt: skip


def generate(seed: int = SEED) -> list[tuple[str, Pair]]:
    r = random.Random(seed)
    kinds = [kind for kind, count in MIX.items() for _ in range(count)]
    r.shuffle(kinds)
    return [(kind, _make(kind, r, n)) for n, kind in enumerate(kinds)]
