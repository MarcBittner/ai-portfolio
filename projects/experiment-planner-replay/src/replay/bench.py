"""Replay a finished campaign with another planner in the team's chair."""

from collections import defaultdict
from math import comb

import numpy as np

from .agents import REFUTED, Claim, decide, evidence
from .campaign import Campaign
from .known import Known, look
from .optimizer import pick

OUTSIDE = 0.05


def _scaled(known: Known, points) -> np.ndarray:
    lo = np.array([a for a, _ in known.ranges])
    width = np.array([(b - a) or 1 for a, b in known.ranges])
    return (np.array(points, float).reshape(-1, len(known.factors)) - lo) / width


def steering(known: Known, claims: list[Claim]) -> np.ndarray | None:
    """1 for a candidate inside all kept claims. The pull of a claim fades as our own results come in."""
    kept = [c for c in claims if c.verdict == "keep"]
    if not kept:
        return None
    outside = np.array([sum(not c.low <= s[known.factors.index(c.factor)] <= c.high for c in kept) for s in known.candidates])
    return OUTSIDE ** (outside / len(kept) * 4 / known.week)


def choose(known: Known, size: int, claims: list[Claim]) -> list[dict]:
    """The next batch as settings, with what the optimizer expects of each."""
    limit = known.objective.kept
    seen = [r for r in known.measured if r.result is not None and (limit is None or r.kept is not None)]
    kept = np.array([r.kept for r in seen], float) if limit is not None else None
    rows = pick(_scaled(known, [r.settings for r in seen]), np.array([r.result for r in seen], float), kept, limit,
                _scaled(known, known.candidates), size, steering(known, claims))
    return [{**{k: v for k, v in p.items() if k != "at"}, "settings": known.candidates[p["at"]]} for p in rows]


def names(c: Campaign, weeks: list[list[str]], settings: list[tuple[float, ...]]) -> list[str]:
    """Which run of the team a pick stands for. Two runs with the same settings are taken in the team's order."""
    taken = {i for w in weeks for i in w}
    shelf = defaultdict(list)
    for r in c.runs:
        if r.id not in taken:
            shelf[r.settings].append(r.id)
    return [shelf[tuple(s)].pop(0) for s in settings]


def best_line(c: Campaign, weeks: list[list[str]]) -> list[float | None]:
    out, best = [], None
    for w in weeks:
        for i in w:
            r = c.by_id[i]
            if c.objective.allows(r) and (best is None or r.result > best):
                best = r.result
        out.append(best)
    return out


def reached(c: Campaign, weeks: list[list[str]]) -> int | None:
    return next((n for n, w in enumerate(weeks, 1) if any(c.objective.reached(c.by_id[i]) for i in w)), None)


def replay(c: Campaign, first: list[str], agents: bool, guard: bool = True) -> list[list[str]]:
    """Play on until the target is reached or no run is left. Uses rules, never a model."""
    weeks, dropped = [first], set()
    while reached(c, weeks) is None and sum(map(len, weeks)) < len(c.runs):
        known = look(c, weeks, guard)
        claims = decide(known, dropped, None, use_model=False)[0] if agents else []
        dropped |= {x.key for x in claims if x.verdict == "drop"}
        weeks.append(names(c, weeks, [p["settings"] for p in choose(known, c.batch, claims)]))
    return weeks


def refuted(c: Campaign) -> set[str]:
    """Papers that the team's own results spoke against at some point of the agents' replay."""
    weeks, out = replay(c, c.weeks[0], agents=True), set()
    for n in range(1, len(weeks) + 1):
        known = look(c, weeks[:n])
        out |= {p.id for p in known.notes if (e := evidence(known, Claim(p.factor, p.low, p.high, "", [p.id], "note"))) and e["t"] < REFUTED}
    return out


def by_chance(c: Campaign, first: list[str]) -> float | None:
    """Exact mean week in which a random order of the other runs reaches the target. None: no run reaches it."""
    if any(c.objective.reached(c.by_id[i]) for i in first):
        return 1.0
    rest = [r for r in c.runs if r.id not in set(first)]
    n, hits = len(rest), sum(c.objective.reached(r) for r in rest)
    if not hits:
        return None
    # Week 1 and one more week for each time that all hits lie behind the first `gone` runs of the order.
    return 1 + sum(comb(n - gone, hits) for gone in range(0, n, c.batch)) / comb(n, hits)


def starts(c: Campaign, count: int) -> list[list[str]]:
    """First weeks to begin from: the team's own, then others drawn from all runs, so that one lucky start does not decide."""
    out, rng = [c.weeks[0]], np.random.default_rng(7)
    ids = sorted(r.id for r in c.runs if r.result is not None and not c.objective.reached(r))
    while len(out) < count:
        out.append([ids[i] for i in sorted(rng.choice(len(ids), min(c.batch, len(ids)), replace=False))])
    return out
