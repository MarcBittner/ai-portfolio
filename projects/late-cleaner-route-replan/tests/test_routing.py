"""Routes worked out by hand on a straight road: the hub is at 0 and one step takes one minute.

A stop takes 4 minutes, loading at the hub 5. Vans leave at 17:30 and must be done by 22:00.
"""
import itertools
import random

from nightdesk.routing import HUB, Job, Van, plan


def t(s):
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def solve(jobs, where, vans=("V1",), mode="return", end="22:00"):
    pos = where | {HUB: 0}
    return plan(jobs, [Van(v, t("17:30"), t(end)) for v in vans], lambda a, b: abs(pos[a] - pos[b]), mode, stop=4, load=5)


def served(p):
    return {s.order: s.at for v in p.vans.values() for s in v if s.kind == "stop"}


ON_TIME = Job("A", "V1", t("18:00"), t("18:40"))
LATE = Job("L", "V1", t("18:00"), t("20:00"), ready=t("18:30"))


def test_the_van_comes_back_for_the_late_bags():
    p = solve([ON_TIME, LATE], {"A": 10, "L": -10})
    # A: there at 17:40, waits for 18:00, done 18:04. Hub 18:14, bags 18:30, loaded 18:35. L at 18:45.
    assert served(p) == {"A": t("18:00"), "L": t("18:45")}
    assert [s.kind for s in p.vans["V1"]] == ["load", "stop", "load", "stop"]
    assert p.vans["V1"][2].at == t("18:35")
    assert p.moved == []


def test_leaving_without_them_moves_the_late_order():
    p = solve([ON_TIME, LATE], {"A": 10, "L": -10}, mode="go")
    assert served(p) == {"A": t("18:00")} and p.moved == ["L"]


def test_holding_the_van_costs_the_on_time_customer():
    # Loaded 18:35, A at 18:45 is five minutes past the end of its window.
    p = solve([ON_TIME, LATE], {"A": 10, "L": -10}, mode="hold")
    assert served(p) == {"L": t("18:45")} and p.moved == ["A"]


def test_an_on_time_customer_is_not_dropped_to_rescue_late_ones():
    # From A at 60 minutes out, no late order can be reached in its window any more.
    a = Job("A", "V1", t("19:00"), t("19:10"))
    late = [Job(x, "V1", t("18:30"), t("19:00"), ready=t("18:15")) for x in "LM"]
    p = solve([a, *late], {"A": 60, "L": -5, "M": -6})
    assert "A" in served(p) and p.moved == ["L", "M"]


def test_part_of_the_order_goes_tonight_when_the_customer_agreed():
    late = Job("L", "V1", t("18:00"), t("19:00"), ready=t("21:00"), part=True)
    p = solve([ON_TIME, late], {"A": 10, "L": 12})
    assert p.partial == ["L"] and p.moved == []
    assert solve([ON_TIME, Job("L", "V1", t("18:00"), t("19:00"), ready=t("21:00"))], {"A": 10, "L": 12}).moved == ["L"]


def test_the_other_van_takes_the_late_order_when_it_can():
    b = Job("B", "V2", t("19:30"), t("21:00"))
    a = Job("A", "V1", t("20:00"), t("20:05"))  # keeps van 1 an hour and a half out
    late = Job("L", "V1", t("18:30"), t("19:30"), ready=t("18:45"))
    p = solve([a, b, late], {"A": 90, "B": 10, "L": -10}, vans=("V1", "V2"))
    assert [s.order for s in p.vans["V2"] if s.kind == "stop"] == ["L", "B"]
    assert p.moved == []


def test_two_partners_late_at_different_times():
    first = Job("L", "V1", t("18:00"), t("18:40"), ready=t("18:00"))
    second = Job("M", "V1", t("19:00"), t("21:00"), ready=t("19:30"))
    # One return only. Going back at 18:00 gets L but not M; both cannot be had. L or M, never both.
    p = solve([first, second], {"L": 10, "M": 10})
    assert len(served(p)) == 1 and len(p.moved) == 1


def test_the_shift_ends():
    p = solve([ON_TIME, LATE], {"A": 10, "L": -10}, end="18:40")
    assert p.moved == ["L"]


def brute(jobs, pos, end):
    """Every order of every choice, with the return to the hub at every place in between."""
    best = (0, 0)
    for n in range(len(jobs) + 1):
        for seq in itertools.permutations(jobs, n):
            for back in range(n + 1):
                for ready in {j.ready for j in jobs if j.ready} | {None}:
                    at, here, ok, late = t("17:30"), 0, True, 0
                    for i, j in enumerate([*seq, None]):
                        if i == back and ready:
                            at, here = max(at + abs(here), ready) + 5, 0
                        if j is None:
                            break
                        if j.ready and not (ready and i >= back and j.ready <= ready):
                            ok = False
                            break
                        at = max(at + abs(here - pos[j.order]), j.start)
                        if at > j.end:
                            ok = False
                            break
                        at, here, late = at + 4, pos[j.order], late + bool(j.ready)
                    if ok and at + abs(here) <= end:
                        best = max(best, (n - late, late))
    return best


def test_small_nights_match_trying_everything():
    rnd = random.Random(7)
    for _ in range(60):
        jobs, pos = [], {}
        for i in range(5):
            start = rnd.randrange(t("18:00"), t("20:00"), 10)
            jobs.append(Job(f"O{i}", "V1", start, start + rnd.choice([20, 40, 60]),
                            ready=t("18:00") + rnd.randrange(0, 90, 10) if i > 2 else None))
            pos[f"O{i}"] = rnd.randrange(-30, 30)
        got = served(solve(jobs, pos, end="20:30"))
        late = sum(1 for j in jobs if j.ready and j.order in got)
        assert (len(got) - late, late) == brute(jobs, pos, t("20:30"))
