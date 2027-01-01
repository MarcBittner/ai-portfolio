"""Tries every order of the releases on the one test system and keeps the best by three written rules."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import combinations, permutations

from relcal.dates import add_workdays, next_night, span, workday_on_or_after

ONE = timedelta(days=1)
RULES = (
    "Fewest days over a contract date, added up over all releases.",
    "Then fewest releases that change their date.",
    "Then fewest days moved, added up.",
    "If still equal: the test days that finish earliest.",
)


@dataclass(frozen=True)
class Placement:
    go: date
    start: date | None = None
    end: date | None = None


@dataclass
class Result:
    placements: dict = field(default_factory=dict)
    orders: int = 0
    problem: str = ""


@dataclass(frozen=True)
class Collision:
    kind: str
    first: str
    second: str
    text: str


class Impossible(Exception):
    pass


def _find_circle(releases):
    waits = {r.key: r.waits_for for r in releases}

    def walk(key, path):
        if key in path:
            return path[path.index(key):]
        for other in waits.get(key, ()):
            found = walk(other, path + [key])
            if found:
                return found
        return None

    for release in releases:
        circle = walk(release.key, [])
        if circle:
            return circle
    return None


def problem_with(cal):
    names = {r.key: r.name for r in cal.releases}
    for release in cal.releases:
        for other in release.waits_for:
            if other not in names:
                return f"{release.name} waits for {other}, which is not in the list. No calendar was made."
    circle = _find_circle(cal.releases)
    if circle:
        listed = " and ".join(names[k] for k in circle)
        return f"{listed} wait for each other in a circle. No calendar was made; someone has to break the circle."
    return ""


def _go_night(cal, release, after_test, placed, floors):
    earliest = max([release.old_date, cal.today, floors.get(release.key, release.old_date)]
                   + [placed[k].go + ONE for k in release.waits_for] + ([after_test + ONE] if after_test else []))
    night = next_night(cal.clients[release.client], earliest, cal.holidays)
    if night is None:
        raise Impossible(f"{release.name} has no night left when it may go live: its freezes cover every window.")
    return night


def _place(cal, release, free, placed, floors):
    start = release.test_started
    if start is None:
        earliest = max([cal.today, release.ready, free] + [placed[k].go + ONE for k in release.waits_for])
        start = workday_on_or_after(earliest, cal.holidays)
    end = add_workdays(start, release.test_days, cal.holidays)
    return Placement(start=start, end=end, go=_go_night(cal, release, end, placed, floors))


def _fixed(cal, floors):
    """What no order can change: live releases, finished tests and the test that is running now."""
    placed, free = {}, cal.today
    for release in cal.releases:
        if release.went_live:
            placed[release.key] = Placement(go=release.went_live)
    for release in cal.releases:
        if release.key not in placed and release.test_finished and all(k in placed for k in release.waits_for):
            placed[release.key] = Placement(go=_go_night(cal, release, release.test_finished, placed, floors))
    for release in cal.releases:
        if release.key not in placed and release.test_started and not release.test_finished:
            placed[release.key] = _place(cal, release, free, {**{k: Placement(go=cal.today) for k in release.waits_for},
                                                              **placed}, floors)
            free = max(free, placed[release.key].end + ONE)
    return placed, free


def score(cal, placements):
    over = moved = days = 0
    for release in cal.releases:
        go = placements[release.key].go
        if release.went_live:
            continue
        over += max(0, (go - release.contract).days)
        moved += go != release.old_date
        days += abs((go - release.old_date).days)
    return over, moved, days


def plan(cal, floors=None):
    """`floors` holds releases that may not go live before a day; used to show what a lasting no-go does."""
    floors = floors or {}
    problem = problem_with(cal)
    if problem:
        return Result(problem=problem)
    try:
        fixed, free = _fixed(cal, floors)
        pending = [r for r in cal.releases if r.key not in fixed]
        best, best_rank, orders = None, None, 0
        for order in permutations(pending):
            seen = set(fixed)
            for release in order:
                if not seen.issuperset(release.waits_for):
                    break
                seen.add(release.key)
            else:
                orders += 1
                placed, system_free = dict(fixed), free
                for release in order:
                    if release.test_finished:
                        placed[release.key] = Placement(go=_go_night(cal, release, release.test_finished, placed,
                                                                     floors))
                        continue
                    placed[release.key] = _place(cal, release, system_free, placed, floors)
                    system_free = placed[release.key].end + ONE
                tested = [placed[r.key] for r in cal.releases if placed[r.key].start]
                rank = (*score(cal, placed), sum(p.end.toordinal() for p in tested), [p.start for p in tested])
                if best_rank is None or rank < best_rank:
                    best, best_rank = placed, rank
    except Impossible as error:
        return Result(problem=str(error))
    return Result(placements={r.key: best[r.key] for r in cal.releases}, orders=orders)


def as_planned(cal):
    """The old calendar as it stands: every test where it was booked, the late one where it now has to be."""
    placed = {}
    for release in cal.releases:
        if release.went_live or release.test_finished:
            placed[release.key] = Placement(go=release.went_live or release.old_date)
            continue
        start = release.test_started or workday_on_or_after(max(release.ready, cal.today), cal.holidays)
        end = add_workdays(start, release.test_days, cal.holidays)
        night = next_night(cal.clients[release.client], max(end + ONE, release.old_date), cal.holidays)
        placed[release.key] = Placement(start=start, end=end, go=night or release.old_date)
    return placed


def collisions(cal):
    if problem_with(cal):
        return []
    placed = as_planned(cal)
    found = []
    tested = [r for r in cal.releases if placed[r.key].start]
    for a, b in combinations(tested, 2):
        first, second = sorted((a, b), key=lambda r: placed[r.key].start)
        shared_from, shared_to = placed[second.key].start, min(placed[a.key].end, placed[b.key].end)
        if shared_from <= shared_to:
            found.append(Collision("test system", first.key, second.key,
                                   f"Test system: {first.team} and {second.team} both want it "
                                   f"{span(shared_from, shared_to)}."))
    for release in tested:
        for key in release.waits_for:
            if not cal.release(key).went_live and placed[release.key].start <= placed[key].go:
                found.append(Collision("waiting", key, release.key,
                                       f"Waiting: {release.team} would start testing before "
                                       f"{cal.release(key).team} is live."))
    return found
