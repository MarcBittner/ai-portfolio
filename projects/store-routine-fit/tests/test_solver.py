"""The hard rule: does a set of steps fit one store day? Cases worked out by hand,
an independent checker for every plan, and brute force as a second opinion."""

import itertools
import random

import pytest

from routinefit.solver import ANYONE, LEAD, TRAINED, Day, Person, Task, fits, solve

H = 4  # quarter hours in one hour; slot 0 is 05:00


def day(people, tasks, handhelds=1, cover=None, breaks=False):
    return Day(
        people=people, tasks=tasks, handhelds=handhelds, cover=cover or {}, breaks=breaks
    )


def person(name, level, start, end):
    return Person(name=name, level=level, start=start, end=end)


def task(id, work, lo, hi, **kw):
    return Task(id=id, work=work, lo=lo, hi=hi, **kw)


def check(d, r):
    """Re-verify a plan person by person, from the seats alone."""
    by_task = {t.id: t for t in d.tasks}
    people = {p.name: p for p in d.people}
    busy = set()
    for name, start, end in r.breaks:
        for s in range(start, end):
            assert (name, s) not in busy
            busy.add((name, s))
    for pl in r.placed:
        t = by_task[pl.id]
        assert t.lo <= pl.start and pl.end <= t.hi
        assert t.crew_min <= pl.crew <= t.crew_max
        assert pl.crew * (pl.end - pl.start) >= t.work
        for s in range(pl.start, pl.end):
            seats = r.seats[pl.id][s]
            assert len(set(seats)) == pl.crew
            for name in seats:
                p = people[name]
                assert p.start <= s < p.end and p.level >= t.level
                assert (name, s) not in busy
                busy.add((name, s))
    for s, need in d.cover.items():
        free = [p for p in d.people if p.start <= s < p.end and (p.name, s) not in busy]
        assert len(free) >= need or s in r.cover_gap
    for s in range(76):
        used = sum(
            pl.crew for pl in r.placed if by_task[pl.id].handheld and pl.start <= s < pl.end
        )
        assert used <= d.handhelds
    pos = {pl.id: pl for pl in r.placed}
    for t in d.tasks:
        if t.id in pos:
            for p in t.after:
                assert p not in pos or pos[p].end <= pos[t.id].start
            for p in t.needs:
                assert p in pos


def test_two_people_need_two_handhelds():
    # 6 h of counting, 3 h before opening: two people side by side, so two handhelds.
    people = [person("T1", TRAINED, 0, 8 * H), person("T2", TRAINED, 0, 8 * H)]
    count = task("count", 24, 0, 12, level=TRAINED, handheld=True, crew_max=2)
    assert solve(day(people, [count], handhelds=1)).dropped == ["count"]
    r = solve(day(people, [count], handhelds=2))
    assert r.fits and r.placed[0].crew == 2


def test_extra_untrained_people_do_not_help_a_trained_step():
    people = [person("T1", TRAINED, 0, 32)] + [person(f"A{i}", ANYONE, 0, 32) for i in range(4)]
    tasks = [
        task("count", 8, 0, 8, level=TRAINED, handheld=True),
        task("pick", 8, 0, 12, level=TRAINED, handheld=True),
    ]
    assert not solve(day(people, tasks, handhelds=2)).fits
    people[1] = person("A0", TRAINED, 0, 32)
    assert solve(day(people, tasks, handhelds=2)).fits


def test_order_is_what_breaks_the_morning():
    # Two free people, 2 h of count then 2 h of filling, 3 h until the deadline.
    people = [person("T1", TRAINED, 0, 32), person("A1", ANYONE, 0, 32)]
    count = task("count", 8, 0, 12, level=TRAINED)
    assert solve(day(people, [count, task("fill", 8, 0, 12)])).fits
    assert not solve(day(people, [count, task("fill", 8, 0, 12, after=["count"])])).fits


def test_floor_cover_is_never_borrowed():
    people = [person("A1", ANYONE, 0, 32), person("A2", ANYONE, 0, 32)]
    cover = {s: 2 for s in range(4, 32)}
    assert solve(day(people, [task("fill", 4, 0, 32)], cover=cover)).placed[0].end <= 4
    assert solve(day(people, [task("fill", 4, 2, 32, crew_max=1)], cover=cover)).dropped == ["fill"]


def test_the_cheaper_step_is_dropped_and_followers_run_on_old_data():
    people = [person("T1", TRAINED, 0, 32)]
    tasks = [
        task("count", 8, 0, 12, weight=5),
        task("orders", 8, 0, 12, weight=100, after=["count"]),
    ]
    r = solve(day(people, tasks))
    assert r.dropped == ["count"] and [p.id for p in r.placed] == ["orders"]


def test_a_step_that_needs_a_dropped_step_is_dropped_too():
    people = [person("A1", ANYONE, 0, 32)]
    tasks = [task("receive", 40, 0, 12, weight=100), task("bookin", 4, 0, 32, needs=["receive"])]
    assert sorted(solve(day(people, tasks)).dropped) == ["bookin", "receive"]


def test_break_takes_a_person_out():
    # 06:00 to 14:00 shift; the break must start between hour 2 and hour 5, so a step that
    # needs the only person from hour 2 to hour 5.5 cannot also be done.
    people = [person("A1", ANYONE, 4, 36)]
    t = task("long", 14, 12, 26)
    assert solve(day(people, [t])).fits
    assert solve(day(people, [t], breaks=True)).dropped == ["long"]


def test_cover_gap_is_reported_not_hidden():
    r = solve(day([person("A1", ANYONE, 0, 8)], [], cover={7: 1, 8: 1, 9: 1}))
    assert r.cover_gap == [8, 9] and not r.fits


def test_leads_can_do_trained_work_but_not_the_reverse():
    t = [task("alarm", 2, 0, 4, level=LEAD)]
    assert solve(day([person("T", TRAINED, 0, 8)], t)).dropped == ["alarm"]
    assert solve(day([person("L", LEAD, 0, 8)], [task("scan", 2, 0, 4, level=TRAINED)])).fits


def brute(d):
    """Lowest total weight of dropped steps, by trying everything. No breaks, small days."""

    def ok(chosen):
        for s in range(12):
            on = [p for p in d.people if p.start <= s < p.end]
            act = [(t, c) for t, c, a, b in chosen if a <= s < b]
            if sum(c for t, c in act if t.handheld) > d.handhelds:
                return False
            for k in (0, 1, 2):
                want = sum(c for t, c in act if t.level >= k) + (d.cover.get(s, 0) if k == 0 else 0)
                if want > sum(p.level >= k for p in on):
                    return False
        ends = {t.id: (a, b) for t, c, a, b in chosen}
        return all(
            q not in ends or ends[q][1] <= a for t, c, a, b in chosen for q in t.after
        )

    best = 10**9
    choices = []
    for t in d.tasks:
        opts = [None]
        for c in range(t.crew_min, t.crew_max + 1):
            dur = -(-t.work // c)
            opts += [(t, c, a, a + dur) for a in range(t.lo, t.hi - dur + 1)]
        choices.append(opts)
    for combo in itertools.product(*choices):
        cost = sum(t.weight for t, c in zip(d.tasks, combo, strict=True) if c is None)
        if cost < best and ok([c for c in combo if c]):
            best = cost
    return best


@pytest.mark.parametrize("seed", range(60))
def test_solver_agrees_with_brute_force(seed):
    rng = random.Random(seed)
    people = [
        person(f"P{i}", rng.randint(0, 2), rng.randint(0, 3), rng.randint(7, 12)) for i in range(3)
    ]
    tasks = []
    for i in range(3):
        lo = rng.randint(0, 3)
        tasks.append(
            task(
                f"t{i}", rng.randint(2, 9), lo, rng.randint(lo + 3, 12),
                level=rng.randint(0, 2), handheld=rng.random() < 0.5,
                crew_max=rng.randint(1, 2), weight=rng.choice([3, 5, 100]),
                after=[f"t{i - 1}"] if i and rng.random() < 0.5 else [],
            )
        )  # fmt: skip
    cover = {s: 1 for s in range(5, 7)} if rng.random() < 0.5 else {}
    d = day(people, tasks, cover=cover)
    r = solve(d)
    check(d, r)
    assert fits(d) == r.fits
    assert sum(t.weight for t in tasks if t.id in r.dropped) == brute(d)
