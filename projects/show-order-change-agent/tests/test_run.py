"""Approval, failure and recovery."""
from datetime import date

import pytest

from showchange import plan, run
from showchange.world import Booking, World


def approve(world, rid, save=lambda: None):
    r = world.request(rid)
    return run.approve(world, r, r.plan["fingerprint"], "Rep lead", save)


def trucks(world):
    return [x.ref for x in world.external.values() if x.kind == "truck" and not x.cancelled]


def own(world, oid="SO-4118"):
    return sorted((b.item, b.depot, b.qty, b.start, b.end, b.hold) for b in world.bookings if b.who == oid)


def rival(world):
    world.bookings.append(Booking(who="x", item="PRF7", depot="ATL", qty=10, start=date(2026, 3, 8),
                                  end=date(2026, 3, 26)))


def test_a_clean_run_changes_stock_contract_and_truck_together(world):
    assert approve(world, "R1").state == "done"
    order = world.orders["SO-4118"]
    assert (order.lines["PRF7"], order.lines["BEM3"]) == (64, 4)
    assert [b[1:3] for b in own(world) if b[0] == "PRF7"] == [("ATL", 12), ("COL", 52)]
    assert [b[1:3] for b in own(world) if b[0] == "BEM3"] == [("COL", 4)]
    assert not any(b.hold for b in world.bookings)
    assert len(trucks(world)) == 1 and world.addenda[0].value == 4320
    assert "48 becomes 64" in world.outbox[0].text


def test_an_approval_is_void_when_the_gear_is_gone(world):
    rival(world)
    before = own(world)
    with pytest.raises(run.Conflict, match="no longer true"):
        approve(world, "R1")
    p = world.request("R1").plan
    assert own(world) == before and not world.external and not world.addenda
    # Atlanta has 4 left. Denver's truck: (4,320 - 2,600) / 4,320 = 39.8%, under the 40% limit.
    assert p["source"]["name"] == "Truck from Denver" and p["margin"] == 39.8
    assert "Orrin 700 Profile free in Atlanta: 14, now 4" in p["changed"]
    assert any(c.startswith("New reason to stop: margin") for c in p["changed"])
    assert approve(world, "R1").state == "done"


def test_an_approval_for_another_plan_is_refused(world):
    with pytest.raises(run.Conflict, match="not the current one"):
        run.approve(world, world.request("R1"), "000000000000", "Rep lead", lambda: None)


@pytest.mark.parametrize(("fault", "already_there"), [("lost_reply", True), ("lost_request", False)])
def test_no_answer_never_leads_to_two_trucks(world, fault, already_there):
    world.fault = fault
    r = approve(world, "R1")
    assert r.state == "stopped" and r.steps[1].state == "unknown"
    assert world.orders["SO-4118"].lines["PRF7"] == 48 and not world.addenda
    assert len(trucks(world)) == already_there
    run.recover(world, world.request("R1"), lambda: None)
    assert r.state == "done" and len(trucks(world)) == 1
    assert ("Not booked again" in r.steps[1].result) == already_there


def test_a_refused_truck_undoes_the_hold_and_brings_a_new_plan(world):
    before = own(world)
    world.fault = "refuse"
    approve(world, "R1")
    r = world.request("R1")
    assert own(world) == before and world.orders["SO-4118"].lines["PRF7"] == 48
    assert r.status == "open" and [s.state for s in r.past_runs[0].steps[:2]] == ["undone", "refused"]
    assert r.plan["source"]["name"] == "Truck from Denver"


def test_a_partner_order_is_cancelled_when_a_later_step_is_refused(world, ask_for):
    # 40 profiles: Columbus 4, Atlanta 14, Denver 20 and 2 from a partner.
    r = ask_for("SO-4118", "Add 40 profiles")
    world.requests.append(r)
    assert [s["from"] for s in r.plan["source"]["trucks"]] == ["ATL", "DEN"]
    calls = []

    def second_truck_refuses():
        steps = r.run.steps if r.run else []
        if len(steps) > 2 and steps[1].state == "done" and not calls:
            calls.append(1)
            world.fault = "refuse"
    run.approve(world, r, r.plan["fingerprint"], "Rep lead", second_truck_refuses)
    assert r.past_runs[0].state == "undone" and trucks(world) == []
    assert [x.cancelled for x in world.external.values()] == [True]


def test_a_crash_at_any_point_ends_with_the_same_result(world):
    """The process dies right after each save in turn. A new process reads the saved copy and recovers."""
    clean = world.model_copy(deep=True)
    approve(clean, "R1")
    start = world.model_dump_json()

    class Died(Exception):
        pass

    points = 0
    for die_at in range(1, 30):
        w, disk, n = World.model_validate_json(start), [start], 0

        def save(w=w, disk=disk, die_at=die_at):
            nonlocal n
            n += 1
            disk[0] = w.model_dump_json()
            if n == die_at:
                raise Died
        try:
            approve(w, "R1", save)
            break
        except Died:
            points += 1
        w = World.model_validate_json(disk[0])
        r = w.request("R1")
        if r.status == "running":
            run.recover(w, r, lambda: None)
        assert w.orders == clean.orders and own(w) == own(clean), die_at
        assert (trucks(w), len(w.addenda), len(w.outbox)) == (trucks(clean), 1, 1), die_at
    assert points >= 9


def test_a_hold_counts_once_against_other_shows(world):
    world.fault = "lost_reply"
    approve(world, "R1")
    from showchange.stock import free
    # 72 less 20 for the other show and 52 for this one: 48 firm and 52 on hold are the same gear.
    assert free(world, "PRF7", "COL", date(2026, 3, 9), date(2026, 3, 16)) == 0
    assert free(world, "PRF7", "ATL", date(2026, 3, 8), date(2026, 3, 13)) == 2


def test_two_runs_on_one_order_do_not_mix(world, ask_for):
    second = ask_for("SO-4118", "Add 2 hazers")
    world.requests.append(second)
    world.fault = "lost_reply"
    approve(world, "R1")
    with pytest.raises(run.Conflict, match="Another run on this order"):
        run.approve(world, second, second.plan["fingerprint"], "Rep lead", lambda: None)
    run.recover(world, world.request("R1"), lambda: None)
    second.plan = plan.make(world, second)
    run.approve(world, second, second.plan["fingerprint"], "Rep lead", lambda: None)
    assert world.orders["SO-4118"].lines["HAZE"] == 4 and world.addenda[1].ref == "SO-4118 / A2"
    assert len(trucks(world)) == 1


def test_a_date_move_is_not_planned_around_a_booked_truck(world, ask_for):
    approve(world, "R1")
    p = ask_for("SO-4118", "Load-in moves one day later").plan
    assert p["verdict"] == "blocked" and "booked truck" in p["blocked"]


def test_a_date_move_moves_the_bookings(world):
    approve(world, "R5")
    rows = [b for b in own(world, "SO-4133") if b[0] == "BEM3"]
    assert [(b[2], b[3]) for b in rows] == [(18, date(2026, 3, 12))]
    assert world.orders["SO-4133"].load_in == date(2026, 3, 13)
