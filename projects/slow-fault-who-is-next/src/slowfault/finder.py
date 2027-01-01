"""Is there one change behind all the failures? Sees tickets, change events and measurements only.

A change is named only if it passes three checks: every failed customer got it before failing; the
measurements of those who got it leave their course on that day, compared on the same days with
those who did not get it; and that same measure stands at its limit at each failure.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import mannwhitneyu

from .model import HOURS_PER_DAY, KEYS, LIMITED, MEASURES, Change, Observed

ALPHA = 0.05
AT_LIMIT = 97.0
LOOK_BACK_HOURS = 12
MIN_SHIFT = 1.0  # points of a limit; a smaller move is no bend even if it is steady
AFTER_DAYS = 7


@dataclass
class Look:
    change: str
    measure: str
    p: float
    p_holm: float
    shift: float


@dataclass
class Candidate:
    change: str
    title: str
    when: dict[str, int]
    got_before: int
    comparable: bool
    bent: list[str]
    at_limit: list[str]
    passed: list[str]
    looks: list[Look]


@dataclass
class Finding:
    verdict: str  # "one", "cannot_tell" or "separate"
    failed: list[str]
    fail_hours: dict[str, int]
    causes: list[str]
    measure: str | None
    candidates: list[Candidate]
    looked: int
    last_change: dict[str, Change]
    at_limit: dict[str, list[str]]


def daily(values: np.ndarray) -> np.ndarray:
    days = values.shape[-1] // HOURS_PER_DAY
    return values[..., : days * HOURS_PER_DAY].reshape(*values.shape[:-1], days, HOURS_PER_DAY).mean(axis=-1)


def departure(days: np.ndarray, d: int) -> np.ndarray | None:
    """How far each series left its course from day d on. Same weekdays are set against each other, so a
    weekly rhythm cancels, and so does a climb that was already under way before d."""
    after = min(AFTER_DAYS, days.shape[-1] - d)
    if after < 1 or d < 7:
        return None
    now = days[..., d : d + after]
    week = days[..., d - 7 : d - 7 + after]
    if d >= 14:
        return (now - 2 * week + days[..., d - 14 : d - 14 + after]).mean(axis=-1)
    return (now - week).mean(axis=-1)


def holm(p: list[float]) -> list[float]:
    order = np.argsort(p, kind="stable")
    out = [0.0] * len(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        out[i] = running
    return out


def value_at_failure(obs: Observed, customer: str, measure: int, hour: int) -> float:
    row = obs.values[obs.row(customer), measure]
    return float(row[max(0, hour - LOOK_BACK_HOURS) : hour + 1].max())


def _compare(obs: Observed, days: np.ndarray, when: dict[str, int]) -> list[tuple[str, float, float]] | None:
    """One test per measure: those with the change against those without it, on the same days."""
    start_days = {c: h // HOURS_PER_DAY for c, h in when.items()}
    controls = [i for i, c in enumerate(obs.customers)
                if c not in when or start_days[c] >= min(start_days.values()) + AFTER_DAYS + 7]
    if len(controls) < 5:
        return None
    moved = {d: departure(days, d) for d in sorted(set(start_days.values()))}
    moved = {d: m for d, m in moved.items() if m is not None}
    treated = [(obs.row(c), d) for c, d in start_days.items() if d in moved]
    if len(treated) < 2:
        return None
    middle = {d: np.median(m[controls], axis=0) for d, m in moved.items()}
    x = np.stack([moved[d][i] - middle[d] for i, d in treated])
    y = np.mean([moved[d][controls] - middle[d] for d in sorted({d for _, d in treated})], axis=0)
    out = []
    for m, key in enumerate(KEYS):
        p = float(mannwhitneyu(x[:, m], y[:, m], alternative="greater").pvalue)
        out.append((key, p, float(np.median(x[:, m]))))
    return out


def find(obs: Observed) -> Finding:
    fail_hours: dict[str, int] = {}
    for t in sorted(obs.tickets, key=lambda t: t.opened):
        fail_hours.setdefault(t.customer, obs.hour(t.opened))
    failed = sorted(fail_hours)
    changes = obs.changes()
    shared: dict[str, dict[str, int]] = {}
    titles: dict[str, str] = {}
    for c in changes:
        shared.setdefault(c.change, {})[c.customer] = obs.hour(c.time)
        titles[c.change] = c.title
    shared = {k: v for k, v in sorted(shared.items()) if len(v) > 1}

    days = daily(obs.values)
    at_limit = {
        c: [KEYS[m] for m in LIMITED if value_at_failure(obs, c, m, fail_hours[c]) >= AT_LIMIT] for c in failed
    }
    candidates: list[Candidate] = []
    looks: list[Look] = []
    for change, when in shared.items():
        got = sum(1 for c in failed if c in when and when[c] <= fail_hours[c])
        results = _compare(obs, days, when)
        here = [Look(change, key, p, 1.0, shift) for key, p, shift in results or []]
        looks += here
        stands = [MEASURES[m][0] for m in LIMITED if failed and all(MEASURES[m][0] in at_limit[c] for c in failed)]
        candidates.append(Candidate(change, titles[change], when, got, results is not None, [], stands, [], here))

    for look, adjusted in zip(looks, holm([x.p for x in looks]), strict=True):
        look.p_holm = adjusted
    for cand in candidates:
        cand.bent = [x.measure for x in cand.looks if x.p_holm < ALPHA and
                     (KEYS.index(x.measure) not in LIMITED or x.shift >= MIN_SHIFT)]
        if failed and cand.got_before == len(failed):
            cand.passed = [m for m in cand.bent if m in cand.at_limit]

    passing = [c for c in candidates if c.passed]
    verdict = "separate" if not passing else "one" if len(passing) == 1 else "cannot_tell"
    last = {}
    for c in failed:
        before = [x for x in changes if x.customer == c and obs.hour(x.time) <= fail_hours[c]]
        if before:
            last[c] = max(before, key=lambda x: (x.time, x.change))
    return Finding(verdict, failed, fail_hours, [c.change for c in passing],
                   passing[0].passed[0] if passing else None, candidates, len(looks), last, at_limit)


def own_explanation(obs: Observed, finding: Finding, customer: str) -> tuple[str | None, Change | None]:
    """For a failure with no shared cause: the measure at its limit, and the customer's own change it left from."""
    stands = finding.at_limit[customer]
    if not stands:
        return None, None
    measure = stands[0]
    days = daily(obs.values[:, KEYS.index(measure)])
    shared = {c.change for c in finding.candidates}
    best: tuple[float, Change | None] = (MIN_SHIFT, None)
    for change in obs.changes():
        hour = obs.hour(change.time)
        if change.customer != customer or change.change in shared or hour > finding.fail_hours[customer]:
            continue
        moved = departure(days, hour // HOURS_PER_DAY)
        if moved is None:
            continue
        shift = float(moved[obs.row(customer)] - np.median(moved))
        if shift > best[0]:
            best = (shift, change)
    return measure, best[1]
