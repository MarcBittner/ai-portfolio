"""Made-up cases from one seed. A World holds the truth the cases are drawn from."""

import random
from dataclasses import dataclass
from datetime import date, timedelta

GROUPS = ("covered", "approval", "copay", "free")
TEAMS = ("day", "evening")
STEPS = ("received", "read", "complete", "checked", "decided", "shipped")

CUT = date(2026, 12, 31)
MONDAY = date(2027, 1, 4)
TODAY_START = date(2026, 10, 5)
PILOT_START = date(2026, 11, 16)
PILOT_END = date(2026, 12, 27)
CHECK_START = date(2026, 12, 14)  # the income papers were checked by a person from here on

TODAY_CASES = 4000
PILOT_CASES = 1600
TODAY_MIX = (0.29, 0.33, 0.21, 0.17)
PILOT_MIX = (0.40, 0.27, 0.20, 0.13)
DAY_TEAM_SHARE = 0.65


@dataclass(slots=True)
class Case:
    number: str
    group: str
    team: str
    received: date
    watched: int | float  # days from receipt to the cut
    # Days after receipt; None when the step has not happened.
    read: float | None
    complete: float | None
    checked: float | None
    decided: float | None
    shipped: float | None
    cancelled: float | None
    sent_back: float | None
    minutes: tuple  # read, complete, check, decide, ship, going round again; None when not done
    income_checked: bool = False


@dataclass(frozen=True)
class Effect:
    """What the AI does to one group. Both zero means it only reads faster."""

    missed: float = 0.0  # share of forms with a missing page that the AI marks as complete
    extra_errors: float = 0.0  # added share of cases sent back for an error


@dataclass(frozen=True)
class World:
    effects: tuple = (Effect(), Effect(), Effect(), Effect(missed=0.8))
    missing: tuple = (0.12, 0.18, 0.15, 0.45)  # share of forms with a page missing or unreadable
    decide: tuple = ((0.2, 1.0), (2.0, 9.0), (1.0, 4.0), (2.0, 5.0))
    errors: float = 0.05
    today_cases: int = TODAY_CASES
    pilot_cases: int = PILOT_CASES
    today_mix: tuple = TODAY_MIX
    pilot_mix: tuple = PILOT_MIX


DECIDE_MINUTES = ((3, 6), (18, 35), (8, 14), (12, 20))


def _case(rng, world, number, g, team, received, ai):
    u = rng.uniform
    checked_by_person = ai and g == 3 and received >= CHECK_START
    effect = world.effects[g]
    missing = rng.random() < world.missing[g]
    late = ai and missing and not checked_by_person and rng.random() < effect.missed

    read = u(0.005, 0.03) if ai else u(1.0, 3.0)
    asked = missing and not late
    complete = read + (u(3.0, 6.0) if asked else u(0.05, 0.4))
    checked = complete + u(0.5, 2.0)
    decided = checked + u(*world.decide[g])
    sent_back, again = None, 0.0
    if late:
        # Nobody asked for the page, so it is found at the decision and the case goes round.
        sent_back, again = decided, u(22, 32)
        decided += u(4.0, 8.0) + u(5.0, 10.0)
    elif rng.random() < world.errors + (effect.extra_errors if ai else 0.0):
        sent_back, again = checked + u(0.0, 0.5), u(18, 30)
        decided += u(0.3, 2.0)
    shipped = decided + u(1.0, 4.0)
    cancelled = u(1.0, 12.0) if rng.random() < 0.04 else None

    m_read = u(3, 6) if ai else u(14, 22)
    m_complete = u(3, 6) + (8 if asked else 0) + (u(8, 12) if checked_by_person else 0)
    minutes = [m_read, m_complete, u(9, 15), u(*DECIDE_MINUTES[g]), u(5, 8), again]

    watched = (CUT - received).days
    end = watched if cancelled is None else min(watched, cancelled)
    times = [t if t <= end else None for t in (read, complete, checked, decided, shipped)]
    for i, t in enumerate(times):
        if t is None:
            minutes[i] = None
    if sent_back is not None and sent_back > end:
        sent_back, minutes[5] = None, 0.0
    if cancelled is not None and (cancelled > watched or times[4] is not None):
        cancelled = None
    return Case(number, GROUPS[g], team, received, watched, *times, cancelled, sent_back,
                tuple(minutes), checked_by_person)


def make_cases(seed, world=None):
    """Return (today's cases, pilot cases)."""
    world = world or World()
    rng = random.Random(seed)
    out = []
    arms = (
        ("T", TODAY_START, world.today_cases, world.today_mix, False),
        ("P", PILOT_START, world.pilot_cases, world.pilot_mix, True),
    )
    for prefix, start, count, mix, ai in arms:
        span = (PILOT_END - start).days + 1
        groups = rng.choices(range(4), weights=mix, k=count)
        cases = []
        for i, g in enumerate(groups):
            # Spread evenly over the weeks, as a steady intake would be.
            received = start + timedelta(days=i * span // count)
            team = "day" if ai or rng.random() < DAY_TEAM_SHARE else "evening"
            cases.append(_case(rng, world, f"{prefix}-{i + 1:05d}", g, team, received, ai))
        out.append(cases)
    return out[0], out[1]


def made_up_world(seed):
    """A world for the count: which groups are harmed is drawn here and kept as the truth."""
    rng = random.Random(f"world-{seed}")
    size = rng.choice((1.0, 1.0, 1.0, 0.6, 0.12))
    effects, harmed = [], []
    for _ in GROUPS:
        kind = rng.choices(("none", "late", "errors"), weights=(0.68, 0.22, 0.10))[0]
        if kind == "late":
            effects.append(Effect(missed=rng.uniform(0.7, 1.0)))
        elif kind == "errors":
            effects.append(Effect(extra_errors=rng.uniform(0.07, 0.12)))
        else:
            effects.append(Effect())
        harmed.append(kind != "none")
    # A harm has to be larger than the limit of the rule, so enough forms lack a page.
    missing = tuple(rng.uniform(0.35, 0.5) if e.missed else rng.uniform(0.1, 0.2) for e in effects)
    world = World(effects=tuple(effects), missing=missing,
                  today_cases=max(500, int(TODAY_CASES * size)), pilot_cases=int(PILOT_CASES * size))
    return world, dict(zip(GROUPS, harmed, strict=True))


MAIN_SEED = 7
# The pilot on the screen: one group is harmed, and the reader catches a few errors in the others.
MAIN_WORLD = World(
    effects=(Effect(extra_errors=-0.01), Effect(extra_errors=-0.01), Effect(extra_errors=-0.02), Effect(missed=0.95)),
    missing=(0.12, 0.18, 0.15, 0.55),
)
BUILD_SEEDS = range(1000, 1040)  # used while building
COUNT_SEEDS = range(5000, 5200)  # fixed before the rule was written; never used to tune it
