"""The four faults on the running lab: the harm to other areas first, then the same break after the cut."""

import pytest

OTHERS = {a: [b for b in ("signin", "therapists", "appointments", "notes", "claims", "payouts") if b != a]
          for a in ("claims", "notes", "payouts", "appointments")}


@pytest.fixture(scope="module")
def before(lab):
    """All six breaks with one service, and what the operating system and the database counted."""
    count = len(lab.processes("lab-w")), lab.connections()
    return lab.run("grid", within=150)["grids"]["one"], count


@pytest.fixture(scope="module")
def after(lab, before):
    lab.run("cut")
    count = len(lab.processes("lab-w")), lab.connections()
    return lab.run("grid", within=150)["grids"]["slices"], count


def share(grid, broken, area):
    return grid[broken]["boxes"][area]["share"]


def route(grid, broken, name):
    return grid[broken]["routes"][name]["share"]


def hurt(grid, broken):
    """The areas outside the broken slice that lost requests, with the late routes, so that a failure explains itself.

    The cut follows the measured grid, and there the first two plans are close. So Sign-in shares a slice with
    Booking in most runs and with Notes in some, and what is in the slice of the fault is not protected."""
    row = grid[broken]
    beside = next(s for s in row["slices"] if broken in s)
    return {a: (row["boxes"][a], {r: x for r, x in row["routes"].items() if r.split("/")[1] == a and x["share"] < 0.95})
            for a in OTHERS[broken] if a not in beside and row["boxes"][a]["share"] < 0.95}


def test_both_layouts_have_the_same_processes_and_connections(before, after):
    assert before[1] == after[1] == (4, 20)


def test_the_cut_keeps_the_three_areas_that_fill_a_limit_apart(after):
    slices = after[0]["notes"]["slices"]
    assert len(slices) == 4
    assert [sum(a in s for a in ("claims", "notes", "payouts")) for s in slices].count(1) == 3, slices
    assert ["claims"] in slices  # it stops the event loop, so nobody can live beside it


def test_every_box_was_measured(before, after):
    for grid, _ in (before, after):
        assert len(grid) == 6
        assert all(box["sent"] > 10 for row in grid.values() for box in row["boxes"].values())


def test_a_blocked_event_loop_takes_everybody_down_until_the_cut(before, after):
    assert all(share(before[0], "claims", b) < 0.5 for b in OTHERS["claims"])
    assert before[0]["claims"]["limits"][0]["what"] == "event loop"
    assert share(after[0], "claims", "claims") < 0.5
    assert not hurt(after[0], "claims")


def test_a_full_thread_pool_stops_def_routes_and_spares_async_ones_until_the_cut(before, after):
    grid = before[0]
    assert grid["notes"]["limits"][0]["what"] == "threads"
    assert all(route(grid, "notes", r) < 0.5 for r in (
        "GET /signin/me", "GET /appointments/{appointment_id}", "GET /claims/{claim_id}"))
    assert all(route(grid, "notes", r) >= 0.95 for r in (
        "GET /signin/session", "GET /therapists/{therapist_id}", "GET /payouts/calendar"))
    assert not hurt(after[0], "notes")


def test_an_empty_database_pool_stops_every_query_until_the_cut(before, after):
    grid = before[0]
    assert grid["payouts"]["limits"][0]["what"] == "database connections"
    assert route(grid, "payouts", "GET /appointments/day") < 0.5
    assert route(grid, "payouts", "GET /signin/session") >= 0.95
    assert not hurt(after[0], "payouts")


def test_the_lock_queue_is_still_there_after_the_cut(before, after):
    for grid, _ in (before, after):
        assert share(grid, "appointments", "appointments") < 0.5
        assert route(grid, "appointments", "GET /therapists/{therapist_id}/openings") < 0.5
        assert route(grid, "appointments", "GET /notes/recent") < 0.5
    # Payouts never touches the table. It went down with the pool it shared, and that part the cut does fix.
    assert share(before[0], "appointments", "payouts") < 0.5
    assert share(after[0], "appointments", "payouts") >= 0.95


def test_a_time_limit_lets_the_queue_clear_and_the_migration_still_gets_through(lab, after):
    row = lab.run("migration", limited=True)["migrations"]["with"]
    assert all(box["share"] >= 0.9 for box in row["boxes"].values())
    assert row["through"] and sum("gives up" in line["text"] for line in row["lines"]) >= 2


def test_all_processes_together_stay_below_480_mb(lab, after):
    assert 100 < lab.most_memory < 480
