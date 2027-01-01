"""When is a new version worse for a client? Cases are compared one by one, never two averages."""
from dataclasses import dataclass
from functools import cache

import numpy as np
from scipy.stats import binom, binomtest, fisher_exact

CHANCE = 0.05  # a difference that chance gives less often than this is not called chance
FALL_WORTH_ASKING = 5  # points of the total; below this a fall that may be chance does not hold a release
FIND_RATE = 0.8  # a suite is large enough when it would find the fall it saw this often
TRUST = 0.8  # the grader must agree with the person this often, on passes and on fails alike
AVERAGE_LIMIT = 2


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    old: str  # one character per run, "1" passed
    new: str


@dataclass(frozen=True)
class Calibration:
    agree: int
    of: int
    trusted: bool


@dataclass(frozen=True)
class Verdict:
    decision: str  # "release", "stop", "cannot tell" or "grader not trusted"
    why: str  # "never", "count", "ok", "few" or "grader"
    broke: list
    improved: list
    worse: int
    better: int
    beyond_chance: bool
    points_old: int
    points_new: int
    needed: int | None = None


@cache
def _fell(old_passes, new_passes, runs):
    table = [[old_passes, runs - old_passes], [new_passes, runs - new_passes]]
    return bool(fisher_exact(table, alternative="greater").pvalue < CHANCE)


def fell(case):
    """The case's passes dropped by more than five runs of the same thing would by chance."""
    return _fell(case.old.count("1"), case.new.count("1"), len(case.old))


def rose(case):
    return _fell(case.new.count("1"), case.old.count("1"), len(case.old))


def _passes(bits):
    return bits.count("1") * 2 > len(bits)


def changed(cases):
    """How many cases went from mostly passing to mostly failing, and back."""
    worse = sum(_passes(c.old) and not _passes(c.new) for c in cases)
    better = sum(_passes(c.new) and not _passes(c.old) for c in cases)
    return worse, better


def p_value(worse, better):
    if not worse + better:
        return 1.0
    return float(binomtest(worse, worse + better, 0.5, alternative="greater").pvalue)


def power(size, n, worse, better):
    """How often a suite of `size` cases would show a fall of the size seen in `worse` and `better` of `n`."""
    share_changed = (worse + better) / n
    share_worse = (worse + 0.5) / (worse + better + 1)
    m = np.arange(size + 1)
    needed = binom.isf(CHANCE, m, 0.5) + 1  # fewest worse cases of m that chance rarely gives
    needed = np.where(binom.sf(needed - 2, m, 0.5) < CHANCE, needed - 1, needed)
    return float(np.sum(binom.pmf(m, size, share_changed) * binom.sf(needed - 1, m, share_worse)))


@cache
def cases_needed(n, worse, better, limit=2000):
    return next((size for size in range(5, limit) if power(size, n, worse, better) >= FIND_RATE), limit)


def calibrate(person, grader):
    """Agreement is asked for separately on what the person passed and failed: a grader that passes all looks good."""
    pairs = list(zip(person, grader, strict=True))
    agree = sum(p == g for p, g in pairs)
    trusted = True
    for mark in (0, 1):
        seen = [g for p, g in pairs if p == mark]
        # With no answer of one sort marked, nobody has seen whether the grader knows that sort.
        if not seen or seen.count(mark) < TRUST * len(seen):
            trusted = False
    return Calibration(agree, len(pairs), trusted)


def _points(bits):
    return round(100 * sum(b.count("1") for b in bits) / sum(len(b) for b in bits))


def judge(cases, may_break, never, calibration=None):
    broke = [c for c in cases if fell(c)]
    improved = [c for c in cases if rose(c)]
    worse, better = changed(cases)
    kinds = {c.kind for c in cases}
    beyond = any(p_value(*changed(group)) < CHANCE
                 for group in [cases] + [[c for c in cases if c.kind == k] for k in kinds])
    old, new = [c.old for c in cases], [c.new for c in cases]
    facts = {"broke": broke, "improved": improved, "worse": worse, "better": better, "beyond_chance": beyond,
                 "points_old": _points(old), "points_new": _points(new)}
    if calibration and not calibration.trusted:
        return Verdict("grader not trusted", "grader", **facts)
    if never and any(c.kind == never for c in broke):
        return Verdict("stop", "never", **facts)
    if len(broke) > may_break:
        return Verdict("stop", "count", **facts)
    fall = facts["points_old"] - facts["points_new"]
    if fall >= FALL_WORTH_ASKING and worse > better and not beyond:
        needed = cases_needed(len(cases), worse, better)
        if needed > len(cases):
            return Verdict("cannot tell", "few", needed=needed, **facts)
    return Verdict("release", "ok", **facts)


def average_rule(cases):
    """The first rule teams use: the average may not fall by more than 2 points."""
    old = sum(c.old.count("1") for c in cases)
    new = sum(c.new.count("1") for c in cases)
    runs = sum(len(c.old) for c in cases)
    return "stop" if 100 * (old - new) > AVERAGE_LIMIT * runs else "release"
