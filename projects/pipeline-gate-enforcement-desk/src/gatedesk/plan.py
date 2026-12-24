"""What to do this week: which gate can be required, who makes which change, and what would alter the advice.

A gate can only be required everywhere at once, so whole gates come first. Hours left over go to the changes that
guard the most releases for each hour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

from .estate import Person
from .model import GATES
from .verdict import SYSTEMS

MOST_STEPS = 20_000
LABEL = {name: system.label for name, system in SYSTEMS.items()}


@dataclass(frozen=True)
class Change:
    """One piece of work in one repository. It can close the gap of several gates."""

    pipeline: str
    gates: tuple[str, ...]
    system: str
    hours: float
    kind: str
    releases: int


@dataclass
class Advice:
    gate: str
    decision: str  # now, after, not_yet
    reason: str
    hours: float
    refused: list[str]
    refused_releases: int


@dataclass
class Plan:
    gates: list[Advice]
    work: dict[Change, str] = field(default_factory=dict)
    left: list[Change] = field(default_factory=list)
    exact: bool = True


class _Limit(Exception):
    pass


def pack(gaps: list[Change], team: list[Person], steps: list[int] | None = None) -> dict[Change, str] | None:
    """Give each change to one person who knows the system and has the hours, or None when that is impossible."""
    steps = steps or [MOST_STEPS]
    able = {g: [i for i, p in enumerate(team) if g.system in p.knows and p.hours >= g.hours] for g in gaps}
    order = sorted(gaps, key=lambda g: (len(able[g]), -g.hours, g.pipeline, g.gates))
    dead = set()

    def place(index: int, left: tuple[float, ...]) -> dict[Change, str] | None:
        if index == len(order):
            return {}
        if (index, left) in dead:
            return None
        steps[0] -= 1
        if steps[0] < 0:
            raise _Limit
        gap = order[index]
        for i in sorted(able[gap], key=lambda i: (len(team[i].knows), i)):
            if left[i] + 1e-9 >= gap.hours:
                rest = place(index + 1, (*left[:i], round(left[i] - gap.hours, 6), *left[i + 1 :]))
                if rest is not None:
                    return {gap: team[i].who, **rest}
        dead.add((index, left))
        return None

    return place(0, tuple(p.hours for p in team))


def plan(gaps: list[Change], team: list[Person], releases: dict[str, int]) -> Plan:
    open_ = {gate: [g for g in gaps if gate in g.gates] for gate in GATES}
    todo = [gate for gate in GATES if open_[gate]]
    exact = True

    def fits(wanted: list[Change], people: list[Person] = team) -> dict[Change, str] | None:
        nonlocal exact
        try:
            return pack(wanted, people)
        except _Limit:
            exact = False
            return None

    def guarded(gate: str) -> int:
        return sum(g.releases for g in open_[gate])

    choices = [c for size in range(len(todo), 0, -1) for c in combinations(todo, size)]
    needed = {c: list(dict.fromkeys(x for g in c for x in open_[g])) for c in choices}
    choices.sort(key=lambda c: (-sum(guarded(g) for g in c), sum(x.hours for x in needed[c])))
    chosen: tuple[str, ...] = ()
    work: dict[Change, str] = {}
    for choice in choices:
        found = fits(needed[choice])
        if found is not None:
            chosen, work = choice, found
            break
    rest = [g for g in gaps if g not in work]
    for gap in sorted(rest, key=lambda g: (-g.releases * len(g.gates) / max(g.hours, 0.1), g.hours, g.pipeline)):
        found = fits([*work, gap])
        if found is not None:
            work = found
    advice = []
    for gate in GATES:
        refused = sorted({g.pipeline for g in open_[gate]})
        count = sum(releases.get(p, 0) for p in refused)
        hours = sum(g.hours for g in open_[gate])
        if not refused:
            advice.append(Advice(gate, "now", "Every pipeline already stops on it. Requiring it refuses nobody.", 0, [], 0))
        elif gate in chosen:
            fit = "fits" if len(open_[gate]) == 1 else "fit"
            reason = f"{_changes(len(open_[gate]))}, {hours:g} h, {fit} into this week. After that, requiring it refuses nobody."
            advice.append(Advice(gate, "after", reason, hours, refused, count))
        else:
            reason = _why_not(gate, open_, chosen, team, fits, guarded)
            advice.append(Advice(gate, "not_yet", reason, hours, refused, count))
    order = sorted(work.items(), key=lambda item: (item[1], -item[0].releases, item[0].pipeline, item[0].gates))
    left = sorted((g for g in gaps if g not in work), key=lambda g: (-g.releases, g.pipeline, g.gates))
    return Plan(advice, dict(order), left, exact)


def _changes(count: int) -> str:
    return "1 change" if count == 1 else f"{count} changes"


def _why_not(gate: str, open_: dict, chosen: tuple, team: list[Person], fits, guarded) -> str:
    gaps = open_[gate]
    total = f"{_changes(len(gaps))}, {sum(g.hours for g in gaps):g} h."
    unread = [g.pipeline for g in gaps if g.system not in LABEL]
    if unread:
        return f"{total} The tool cannot read {' and '.join(unread)}, so nobody can say what a bad release does there. Repair that first."
    if fits(gaps) is not None:
        names = " and ".join(GATES[c] for c in chosen)
        return (f"{total} It would fit, but not beside {names}. That choice closes a gap for {sum(guarded(c) for c in chosen)} "
                f"releases a week, counted for each gate, and this one for {guarded(gate)}.")  # fmt: skip
    needed = sorted({g.system for g in gaps})
    known = {s for p in team for s in p.knows}
    strange = [LABEL[s] for s in needed if s not in known]
    if strange:
        return f"{total} Nobody on the team knows {' or '.join(strange)}."
    why = "The hours are there, but they do not divide: no split gives each change to one person with enough time."
    for size in range(1, len(needed) + 1):
        short = None
        for group in combinations(needed, size):
            need = sum(g.hours for g in gaps if g.system in group)
            have = sum(p.hours for p in team if set(group) & set(p.knows))
            if need > have and (short is None or need - have > short[1] - short[2]):
                short = (group, need, have)
        if short:
            group, need, have = short
            why = f"It takes {need:g} h of {' and '.join(LABEL[s] for s in group)}, and the people who know it have {have:g} h."
            break
    more = None
    for extra in (0.5 * n for n in range(1, 41)):
        for index, person in enumerate(team):
            people = [*team[:index], person.model_copy(update={"hours": person.hours + extra}), *team[index + 1 :]]
            if fits(gaps, people) is not None:
                more = (extra, person.who)
                break
        if more:
            break
    tail = f" {more[0]:g} h more for {more[1]} would make it fit on its own." if more else " More hours for one person are not enough."
    return f"{total} {why}{tail}"
