"""Gathers small signals into cases by person or computer.

The engine sees signals, points and the line. It is never told which signals belong to an attack.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

CAP_PER_DAY = 2
# Weight in quarters for a signal from today, yesterday and the day before. Whole numbers, so sums are exact.
FADE = (4, 2, 1)
JOIN_MINUTES = 24 * 60


@dataclass(frozen=True)
class Signal:
    id: int
    day: int
    minute: int
    entity: str
    rule: str

    @property
    def at(self) -> int:
        return (self.day - 1) * 1440 + self.minute


@dataclass(frozen=True)
class Part:
    signal: Signal
    quarters: int

    @property
    def points(self) -> float:
        return self.quarters / 4


@dataclass(frozen=True)
class Case:
    entity: str
    opened_at: int
    opening_quarters: int
    opening_count: int
    parts: tuple[Part, ...]

    @property
    def score(self) -> float:
        return self.opening_quarters / 4


def gather(signals: Iterable[Signal], points: Mapping[str, int], line: int) -> list[Case]:
    by_entity: dict[str, list[Signal]] = defaultdict(list)
    # Sorting here is what makes the result independent of arrival order.
    for signal in sorted(signals, key=lambda s: (s.at, s.id)):
        by_entity[signal.entity].append(signal)
    cases: list[Case] = []
    for entity, own in by_entity.items():
        cases.extend(_cases_for(entity, own, points, line))
    return sorted(cases, key=lambda c: (c.opened_at, c.entity))


def peak(signals: Iterable[Signal], points: Mapping[str, int]) -> float:
    """The highest score one person or computer reaches with these signals."""
    own = sorted(signals, key=lambda s: (s.at, s.id))
    return max((score for _, _, _, score in _scores(own, points)), default=0) / 4


def _scores(signals: list[Signal], points: Mapping[str, int]):
    """Each signal with its capped points, the signals still counting, and the score in quarters."""
    fired: dict[tuple[int, str], int] = defaultdict(int)
    counted: list[tuple[Signal, int]] = []
    for signal in signals:
        fired[signal.day, signal.rule] += 1
        value = points[signal.rule] if fired[signal.day, signal.rule] <= CAP_PER_DAY else 0
        counted.append((signal, value))
        recent = [(s, v) for s, v in counted if signal.day - s.day < len(FADE)]
        yield signal, value, recent, sum(v * FADE[signal.day - s.day] for s, v in recent)


def _cases_for(entity: str, signals: list[Signal], points: Mapping[str, int], line: int) -> list[Case]:
    found: list[tuple[int, int, int, list[Part]]] = []
    for signal, value, recent, score in _scores(signals, points):
        if found and signal.at - found[-1][0] < JOIN_MINUTES:
            found[-1][3].append(Part(signal, value * FADE[0]))
        elif score >= line * 4:
            parts = [Part(s, v * FADE[signal.day - s.day]) for s, v in recent]
            found.append((signal.at, score, len(parts), parts))
    return [Case(entity, opened, score, count, tuple(parts)) for opened, score, count, parts in found]
