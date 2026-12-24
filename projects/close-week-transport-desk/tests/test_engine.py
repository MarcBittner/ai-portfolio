import itertools
import random
import time

import pytest

from cases import SECOND, desk, prod, random_desk, tr
from transportdesk.advice import review
from transportdesk.engine import AFTER, FIRST, SECOND_W, best_plan, blockers, simulate, total_cost
from transportdesk.sample import sample


def plan_of(d):
    return best_plan(d).windows


# --- what an import does to production -------------------------------------------------


def test_an_export_takes_the_whole_object_so_an_older_change_travels_along():
    d = desk(tr("A", 10, "PAYFILE"), tr("B", 12, "PAYFILE"))
    after = simulate(d, {"B": FIRST})
    assert after.contents["PAYFILE"] == {"A", "B"}
    assert [(p.kind, p.object, p.change, p.by) for p in after.problems] == [("carried", "PAYFILE", "A", "B")]


def test_an_older_release_undoes_the_newer_version_in_production():
    d = desk(tr("A", 10, "REVENUE"), production=[prod("P", 1, "REVENUE"), prod("FIX", 20, "REVENUE")])
    after = simulate(d, {"A": FIRST})
    assert after.contents["REVENUE"] == {"P", "A"}
    assert [(p.kind, p.change, p.by) for p in after.problems] == [("undone", "FIX", "A")]


def test_the_wrong_window_order_undoes_the_change_made_the_night_before():
    d = desk(tr("A", 10, "X"), tr("B", 12, "X"))
    after = simulate(d, {"B": FIRST, "A": SECOND_W})
    assert after.contents["X"] == {"A"}
    assert ("undone", "B", "A") in [(p.kind, p.change, p.by) for p in after.problems]


def test_a_program_that_uses_a_table_that_is_not_there():
    d = desk(tr("T", 10, "ZTABLE"), tr("B", 12, "PAYFILE", uses=["ZTABLE"]))
    assert [(p.kind, p.object, p.change) for p in simulate(d, {"B": FIRST}).problems] == [("missing", "ZTABLE", "T")]
    assert simulate(d, {"T": FIRST, "B": FIRST}).problems == []


def test_a_program_tested_against_a_newer_class_than_production_has():
    d = desk(tr("C", 10, "ZCLASS"), tr("B", 12, "REPORT", uses=["ZCLASS"]), production=[prod("P", 1, "ZCLASS")])
    assert [p.kind for p in simulate(d, {"B": FIRST}).problems] == ["untested pair"]


def test_a_clean_release_is_built_on_production_and_leaves_the_other_change_out():
    d = desk(tr("A", 10, "PAYFILE", test="failed"), tr("B", 12, "PAYFILE", clean=True), production=[prod("P", 1, "PAYFILE")])
    after = simulate(d, {"B": SECOND_W})
    assert after.contents["PAYFILE"] == {"P", "B"}
    assert after.problems == []


# --- the plan ----------------------------------------------------------------------------


def test_a_blocked_change_holds_back_the_one_that_carries_it():
    d = desk(tr("A", 10, "PAYFILE", test="failed"), tr("B", 12, "PAYFILE", miss_cost=64_000))
    assert plan_of(d) == {"A": AFTER, "B": AFTER}
    d.queue[1].clean = True
    assert plan_of(d) == {"A": AFTER, "B": SECOND_W}


def test_an_open_test_can_make_the_second_window_only():
    d = desk(tr("A", 10, "X", test="open", test_due=SECOND), tr("B", 12, "X", day_cost=10))
    assert plan_of(d) == {"A": SECOND_W, "B": SECOND_W}


def test_an_open_test_without_a_date_waits():
    assert plan_of(desk(tr("A", 10, "X", test="open"))) == {"A": AFTER}


def test_nobody_approves_their_own_change():
    for approver in ("", "Dev", " dev "):
        assert plan_of(desk(tr("A", 10, "X", approver=approver))) == {"A": AFTER}


def test_a_close_program_needs_its_nights_before_the_freeze():
    # 28 Sep to 30 Sep is two nights, 29 Sep to 30 Sep is one.
    d = desk(tr("A", 10, "X", in_close=True, test="open", test_due=SECOND))
    assert plan_of(d) == {"A": SECOND_W}
    d.calendar.nights = 2
    assert plan_of(d) == {"A": AFTER}


def test_hours_go_to_the_changes_that_cost_most_to_delay():
    # 10 hours: 6+4 is worth 9,000, the single 8-hour change 8,000.
    q = [tr("A", 10, "X", watch_hours=8, miss_cost=8000), tr("B", 11, "Y", watch_hours=6, miss_cost=5000), tr("C", 12, "Z", watch_hours=4, miss_cost=4000)]
    best = best_plan(desk(*q, analyst=10))
    assert best.windows == {"A": AFTER, "B": FIRST, "C": FIRST}
    assert best.cost == 8000


def test_the_cost_of_waiting_by_hand():
    # Reopening is 10 days after 28 Sep. Second window: 1 day x 100. After close: 2,000 + 10 x 100.
    d = desk(tr("A", 10, "X", miss_cost=2000, day_cost=100))
    assert total_cost(d, {"A": FIRST}) == 0
    assert total_cost(d, {"A": SECOND_W}) == 100
    assert total_cost(d, {"A": AFTER}) == 3000


def test_rework_takes_the_developers_hours():
    d = desk(
        tr("A", 10, "X", clean=True, rework_hours=10, miss_cost=64_000),
        tr("B", 11, "Y", clean=True, rework_hours=8, miss_cost=22_000), dev=14,
    )
    assert plan_of(d) == {"A": SECOND_W, "B": AFTER}


def test_two_releases_of_one_object_never_share_a_night_when_one_is_rebuilt():
    d = desk(tr("A", 10, "X", miss_cost=500), tr("B", 12, "X", clean=True, miss_cost=900))
    assert plan_of(d) == {"A": FIRST, "B": SECOND_W}


def test_the_plan_equals_the_cheapest_import_that_breaks_nothing_in_the_simulation():
    """The planner reasons with rules between transports, the simulation replays the imports. They must agree."""
    rng = random.Random(7)
    moved = 0
    for _ in range(2000):
        d = random_desk(rng)
        by_id = {t.id: t for t in d.queue}
        cheapest = None
        for combo in itertools.product([FIRST, SECOND_W, AFTER], repeat=len(d.queue)):
            windows = dict(zip(by_id, combo, strict=True))
            going = [t for t in d.queue if windows[t.id] != AFTER]
            if any(blockers(d, t, windows[t.id]) for t in going) or simulate(d, windows).problems:
                continue
            watch = sum(t.watch_hours for t in going)
            rework = sum(t.rework_hours for t in going if t.clean)
            if watch > d.team[1].free or rework > d.team[0].free:
                continue
            cost = total_cost(d, windows)
            cheapest = cost if cheapest is None else min(cheapest, cost)
        got = best_plan(d)
        assert got.cost == cheapest
        assert simulate(d, got.windows).problems == []
        moved += any(w != AFTER for w in got.windows.values())
    assert moved > 1000


def test_a_full_queue_is_planned_quickly():
    rng = random.Random(3)
    q = [tr(f"T{i}", 1 + i, f"O{i}", watch_hours=rng.randint(3, 9), miss_cost=rng.randint(900, 1100), day_cost=rng.randint(0, 9)) for i in range(14)]
    start = time.perf_counter()
    assert best_plan(desk(*q, analyst=41)).exact
    assert time.perf_counter() - start < 1.0


# --- the sample, worked by hand -----------------------------------------------------------


def test_the_sample_first_plan():
    d = sample()
    got = best_plan(d)
    where = {t.id[-3:]: got.windows[t.id] for t in d.queue}
    assert where == {
        "401": AFTER, "406": FIRST, "409": AFTER, "411": AFTER, "413": AFTER, "416": SECOND_W, "418": FIRST,
        "420": SECOND_W, "425": FIRST, "427": AFTER, "429": FIRST,
    }


@pytest.mark.parametrize("anyway,kind,change", [("409", "carried", "401"), ("411", "undone", "415")])
def test_the_sample_traps(anyway, kind, change):
    d = sample()
    t = next(t for t in d.queue if t.id.endswith(anyway))
    windows = {**best_plan(d).windows, t.id: FIRST}
    assert [(p.kind, p.change[-3:]) for p in simulate(d, windows).problems] == [(kind, change)]


def test_a_long_chain_on_one_object_is_explained_quickly():
    start = time.perf_counter()
    r = review(desk(*[tr(f"T{i}", 1 + i, "X", watch_hours=0) for i in range(14)]))
    assert all(t["window"] == FIRST for t in r["transports"])
    assert time.perf_counter() - start < 1.0
