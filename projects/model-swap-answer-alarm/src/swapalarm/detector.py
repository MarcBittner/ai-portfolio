"""The alarm. It is handed (time, kind, scorer verdict) and the scorer check, and can read nothing else."""

import math
from collections import deque
from dataclasses import dataclass, field

SHIFT = 0.15  # the alarm is set to find a wrong share this much above the usual one
CHECK_LIMIT = 4  # of 40 stored answers: this many moved verdicts means the scorer changed
WINDOW = 3600


def steps(usual: float) -> tuple[float, float]:
    """What a wrong and a right answer add to a kind's running sum (a Bernoulli CUSUM)."""
    worse = usual + SHIFT
    return math.log(worse / usual), math.log((1 - worse) / (1 - usual))


@dataclass
class Seen:
    alarms: dict = field(default_factory=dict)
    series: dict = field(default_factory=dict)
    scorer_changed_at: int | None = None


def watch(scored, usual: dict, limit: float, checks=()) -> Seen:
    """scored: (seconds, kind, wrong) in time order. checks: (seconds, verdicts that moved) in time order."""
    seen = Seen(series={kind: [] for kind in usual})
    add = {kind: steps(share) for kind, share in usual.items()}
    total = dict.fromkeys(usual, 0.0)
    pending = deque(checks)
    for t, kind, wrong in scored:
        while pending and pending[0][0] <= t:
            when, moved = pending.popleft()
            if moved >= CHECK_LIMIT and seen.scorer_changed_at is None:
                seen.scorer_changed_at = when
        if kind in seen.alarms:
            continue
        total[kind] = max(0.0, total[kind] + add[kind][0 if wrong else 1])
        seen.series[kind].append((t, total[kind]))
        if total[kind] > limit and seen.scorer_changed_at is None:
            seen.alarms[kind] = t
    return seen


def simple(scored, usual: dict, gap: float, min_scores: int) -> dict:
    """The usual alert: a kind's wrong share over the last hour is `gap` above usual, on enough scores."""
    recent = {kind: deque() for kind in usual}
    wrongs = dict.fromkeys(usual, 0)
    alarms = {}
    for t, kind, wrong in scored:
        last = recent[kind]
        last.append((t, wrong))
        wrongs[kind] += wrong
        while last[0][0] <= t - WINDOW:
            wrongs[kind] -= last.popleft()[1]
        if kind not in alarms and len(last) >= min_scores and wrongs[kind] / len(last) - usual[kind] >= gap:
            alarms[kind] = t
    return alarms
