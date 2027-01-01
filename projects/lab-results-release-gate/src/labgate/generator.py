"""Made-up deliveries from a made-up laboratory, with a ledger of what was done to each test.

The ledger is the answer key. The checks get a `Feed` and never see the ledger.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass, field

SEED = 20270101

# id: (true control value as -log10 mol/L, repeatability of one measurement in the same units)
TESTS = {
    "binding": (8.1, 0.09),
    "growth-a": (7.4, 0.16),
    "growth-b": (7.1, 0.14),
    "selectivity": (6.2, 0.12),
    "liver": (5.9, 0.20),
    "heart": (5.4, 0.18),
}
NEW, REPEATED = 20, 10
MICRO_SPELLINGS = ["uM", "\u00b5M", "\u03bcM", "umol/L"]

# Per half of 30 deliveries: 13 with nothing done to them, 17 with one thing done to 1 or 2 tests.
PLAN = [
    ("label_and_values", 1),
    ("label_and_values", 2),
    ("values_only", 2),
    ("values_only", 1),
    ("values_only_pico", 1),
    ("second_half", 1),
    ("second_half", 1),
    ("new_rows_only", 1),
    ("new_series", 2),
    ("new_series", 1),
    ("new_control_lot", 1),
    ("new_control_lot", 1),
    ("control_missing", 1),
    ("drift", 1),
    ("drift", 1),
    ("by_weight", 1),
    ("sent_twice", 2),
]

# Whether the results are fit for research as delivered. This is the truth the checks are graded against.
GOOD_KINDS = {"clean", "label_and_values", "new_series", "new_control_lot", "control_missing"}

KIND_NAMES = {
    "clean": "nothing was done to the test",
    "label_and_values": "label and values both changed to micromolar, correctly",
    "values_only": "values written in micromolar, label kept at nanomolar",
    "values_only_pico": "values written in picomolar, label kept at nanomolar",
    "second_half": "only the second half of the rows changed unit",
    "new_rows_only": "only the rows of never-measured compounds changed unit",
    "new_series": "new compounds really are a thousand times stronger",
    "new_control_lot": "a new lot of the control compound",
    "control_missing": "the control compound is not in the file",
    "drift": "every result drifted by a factor of three",
    "by_weight": "a concentration by weight, not by amount",
    "sent_twice": "the same results sent a second time",
}


@dataclass
class Row:
    compound: str
    value: float
    unit: str
    control: bool = False


@dataclass
class Feed:
    """One test inside one delivery, with what was already known before it arrived."""

    test: str
    rows: list[Row]
    control_runs: list[float]
    previous: dict[str, float]
    loaded: set[str] = field(default_factory=set)


@dataclass
class Delivery:
    number: int
    feeds: dict[str, Feed]
    ledger: dict[str, str]


def fingerprint(rows: list[Row]) -> str:
    text = "|".join(f"{r.compound},{r.value!r},{r.unit}" for r in rows)
    return hashlib.sha256(text.encode()).hexdigest()


def _sig(x: float) -> float:
    return float(f"{x:.3g}")


def _feed(rng: random.Random, test: str, kind: str, serial: int) -> Feed:
    control_true, sd = TESTS[test]
    runs = [round(rng.gauss(control_true, sd), 3) for _ in range(20)]
    base = 1000 + serial * 40
    compounds = [f"CMP-{base + i}" for i in range(NEW + REPEATED)]
    repeated = set(rng.sample(compounds, REPEATED))
    truth = {c: rng.uniform(5.0, 8.5) for c in compounds}
    previous = {c: round(rng.gauss(truth[c], sd), 3) for c in compounds if c in repeated}
    drift = math.log10(3) * rng.choice([-1, 1]) if kind == "drift" else 0.0
    rows = []
    for c in compounds:
        p = truth[c] + rng.gauss(0, sd) + drift
        if kind == "new_series" and c not in repeated:
            p += 3
        rows.append(Row(c, 10 ** (9 - p), "nM"))
    control_p = rng.gauss(control_true, sd) + drift
    if kind == "new_control_lot":
        control_p += rng.choice([-1, 1]) * rng.uniform(0.45, 1.1)
    control = Row(f"REF-{list(TESTS).index(test) + 1:02d}", 10 ** (9 - control_p), "nM", control=True)
    rng.shuffle(rows)
    rows.insert(rng.randrange(len(rows) + 1), control)

    if kind == "label_and_values":
        spelling = rng.choice(MICRO_SPELLINGS)
        for r in rows:
            r.value, r.unit = r.value / 1000, spelling
    elif kind == "values_only":
        for r in rows:
            r.value /= 1000
    elif kind == "values_only_pico":
        for r in rows:
            r.value *= 1000
    elif kind == "second_half":
        for r in rows[len(rows) // 2 :]:
            r.value /= 1000
    elif kind == "new_rows_only":
        for r in rows:
            if not r.control and r.compound not in previous:
                r.value /= 1000
    elif kind == "control_missing":
        rows = [r for r in rows if not r.control]
    elif kind == "by_weight":
        for r in rows:
            r.value, r.unit = r.value * 450 / 1_000_000, "ug/mL"
    for r in rows:
        r.value = _sig(r.value)

    feed = Feed(test, rows, runs, previous)
    if kind == "sent_twice":
        feed.loaded.add(fingerprint(rows))
    return feed


def _delivery(rng: random.Random, number: int, done: dict[str, str]) -> Delivery:
    feeds, ledger = {}, {}
    for i, test in enumerate(TESTS):
        kind = done.get(test, "clean")
        feeds[test] = _feed(rng, test, kind, number * len(TESTS) + i)
        ledger[test] = kind
    return Delivery(number, feeds, ledger)


def past_deliveries(seed: int = SEED) -> list[Delivery]:
    """Sixty deliveries. Each half of thirty holds every kind of case."""
    rng = random.Random(seed)
    out = []
    for half in range(2):
        plan: list[tuple[str, int] | None] = [*PLAN, *[None] * (30 - len(PLAN))]
        rng.shuffle(plan)
        for i, item in enumerate(plan):
            done = {t: item[0] for t in rng.sample(list(TESTS), item[1])} if item else {}
            out.append(_delivery(rng, half * 30 + i + 1, done))
    return out


# The five deliveries a visitor can choose, the first one chosen already.
PREPARED = {
    "changed-units": (
        "This morning: the units changed",
        {"selectivity": "values_only", "liver": "values_only"},
    ),
    "relabelled": ("Label and values both in micromolar", {"binding": "label_and_values", "heart": "label_and_values"}),
    "new-series": ("A much stronger new series", {"binding": "new_series", "growth-a": "new_series"}),
    "control-doubts": ("New control lot, one control missing", {"binding": "new_control_lot", "heart": "control_missing"}),
    "half-and-weight": ("Half a test changed, one by weight", {"growth-b": "second_half", "liver": "by_weight"}),
}


# The second draw of this one: in the first, ordinary noise sent two untouched tests to a person.
DRAWS = {"relabelled": 1}


def prepared(key: str) -> Delivery:
    rng = random.Random(f"{SEED}:{key}:{DRAWS.get(key, 0)}")
    return _delivery(rng, 100 + list(PREPARED).index(key), PREPARED[key][1])
