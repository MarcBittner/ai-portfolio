"""When may a new version go out? Pure code: pass counts in, a verdict out."""
from dataclasses import dataclass

from scipy.stats import binomtest, fisher_exact

RUNS = 5
LIMIT = 0.05  # a result this likely by chance, or likelier, is not counted as a change
NOTICEABLE = 0.05  # a net loss of more than 5 cases in 100 that the test cannot confirm is "cannot tell"
AGREE_AT_LEAST = 0.85
CATCH_AT_LEAST = 0.5


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    old: int  # runs passed, out of RUNS
    new: int


@dataclass(frozen=True)
class Rule:
    may_break: int  # cases that worked before and may now be broken
    never: str | None  # a kind of case in which none may break


@dataclass(frozen=True)
class Verdict:
    decision: str  # "release", "stop", "cannot tell"
    why: str  # "protected", "too many", "real fall", "too few", "within rule"
    old_score: int
    new_score: int
    worse: int  # cases right before (most runs) and wrong now
    better: int
    p: float
    broken: list[str]
    protected_broken: list[str]
    fell_in: str | None = None  # kind (or None for all cases) of a fall beyond chance
    needed: int | None = None


def broke(old: int, new: int, runs: int = RUNS) -> bool:
    """The runs of one case are separate draws, so Fisher's exact test, one side: did passes fall?"""
    if new >= old:
        return False
    return fisher_exact([[old, runs - old], [new, runs - new]], alternative="greater").pvalue <= LIMIT


def chance_p(worse: int, better: int) -> float:
    """Paired exact test on the cases that changed: how often would a fair coin give this many or more worse?"""
    if worse + better == 0:
        return 1.0
    return float(binomtest(worse, worse + better, 0.5, alternative="greater").pvalue)


def cases_needed(worse: int, better: int, total: int) -> int | None:
    """Smallest set in which the same shares of worse and better cases would pass the test."""
    for n in range(total + 1, 5001):
        if chance_p(n * worse // total, n * better // total) <= LIMIT:
            return n
    return None


def _changed(cases: list[Case]) -> tuple[int, int]:
    half = RUNS // 2 + 1
    worse = sum(c.old >= half > c.new for c in cases)
    better = sum(c.new >= half > c.old for c in cases)
    return worse, better


def _score(passes: list[int]) -> int:
    return round(100 * sum(passes) / (RUNS * len(passes)))


def judge(cases: list[Case], rule: Rule) -> Verdict:
    worse, better = _changed(cases)
    broken = [c for c in cases if broke(c.old, c.new)]
    protected = [c.id for c in broken if c.kind == rule.never]
    facts = {
        "old_score": _score([c.old for c in cases]), "new_score": _score([c.new for c in cases]),
        "worse": worse, "better": better, "p": chance_p(worse, better),
        "broken": [c.id for c in broken], "protected_broken": protected,
    }
    if protected:
        return Verdict("stop", "protected", **facts)
    if len(broken) > rule.may_break:
        return Verdict("stop", "too many", **facts)
    for kind in [None, *sorted({c.kind for c in cases})]:
        w, b = _changed([c for c in cases if kind is None or c.kind == kind])
        if w - b > rule.may_break and chance_p(w, b) <= LIMIT:
            return Verdict("stop", "real fall", **facts, fell_in=kind)
    if (worse - better) / len(cases) > NOTICEABLE and facts["p"] > LIMIT:
        return Verdict("cannot tell", "too few", **facts, needed=cases_needed(worse, better, len(cases)))
    return Verdict("release", "within rule", **facts)


@dataclass(frozen=True)
class Agreement:
    agree: int
    total: int
    caught: int  # of the answers the person failed, how many the grader failed too
    person_failed: int
    used: bool


def agreement(person: list[int], grader: list[int]) -> Agreement:
    total = len(person)
    agree = sum(h == g for h, g in zip(person, grader, strict=True))
    failed = sum(not h for h in person)
    caught = sum(not h and not g for h, g in zip(person, grader, strict=True))
    used = agree >= AGREE_AT_LEAST * total and (failed == 0 or caught >= CATCH_AT_LEAST * failed)
    return Agreement(agree, total, caught, failed, used)
