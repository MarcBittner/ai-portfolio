"""The way it is usually done, set up properly: a shared calendar marks the collisions and a manager
settles them one after the other, the release with the nearer contract date first."""

from datetime import timedelta

from relcal.dates import add_workdays, next_night, workday_on_or_after
from relcal.planner import Placement, as_planned

ONE = timedelta(days=1)


def _waits_on(cal, key, other, seen=()):
    waits = cal.release(key).waits_for
    return other in waits or any(_waits_on(cal, k, other, (*seen, key)) for k in waits if k not in seen)


def _move(cal, placed, release, not_before):
    earliest = max([not_before, release.ready, cal.today] + [placed[k].go + ONE for k in release.waits_for])
    start = workday_on_or_after(earliest, cal.holidays)
    end = add_workdays(start, release.test_days, cal.holidays)
    night = next_night(cal.clients[release.client],
                       max([end + ONE, release.old_date] + [placed[k].go + ONE for k in release.waits_for]),
                       cal.holidays)
    placed[release.key] = Placement(start=start, end=end, go=night)


def _first_collision(cal, placed):
    """(day, winner, loser) of the earliest collision on the calendar, or None."""
    found = []
    tested = [r for r in cal.releases if placed[r.key].start]
    for release in tested:
        if release.test_started:
            continue
        for key in release.waits_for:
            if placed[release.key].start <= placed[key].go:
                found.append((placed[release.key].start, cal.release(key), release, placed[key].go))
    for i, a in enumerate(tested):
        for b in tested[i + 1:]:
            begin = max(placed[a.key].start, placed[b.key].start)
            if begin > min(placed[a.key].end, placed[b.key].end):
                continue

            def rank(r, other):
                return (not r.test_started, not _waits_on(cal, other.key, r.key), r.contract)

            first, second = (a, b) if rank(a, b) <= rank(b, a) else (b, a)
            found.append((begin, first, second, placed[first.key].end))
    return min(found, key=lambda f: (f[0], f[2].key)) if found else None


def settle(cal):
    placed = as_planned(cal)
    while (hit := _first_collision(cal, placed)) is not None:
        _, _, loser, free_after = hit
        _move(cal, placed, loser, free_after + ONE)
    return placed
