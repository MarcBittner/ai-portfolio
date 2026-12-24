"""Stock, sourcing, price and limits, against figures worked out by hand."""
from datetime import date

from showchange import plan
from showchange.stock import free
from showchange.world import Booking


def d(m, n):
    return date(2026, m, n)


def held(p):
    return {x["name"] for x in p["rules"] if not x["ok"]}


def test_stock_counts_the_worst_day_not_the_sum(world):
    # 72 profiles, 48 on this show. 20 are out until 16 March and 12 from the 19th: never 32 at once.
    assert free(world, "PRF7", "COL", d(3, 9), d(3, 25)) == 72 - 48 - 20
    assert free(world, "PRF7", "COL", d(3, 17), d(3, 18)) == 72 - 48
    # One day past the end of a booking is free again, the last day is not.
    assert free(world, "BEM3", "ATL", d(3, 12), d(3, 12), "SO-4133") == 18
    assert free(world, "BEM3", "ATL", d(3, 13), d(3, 13), "SO-4133") == 48


def test_the_hero_request(world):
    p = world.request("R1").plan
    row = next(x for x in p["rows"] if x["item"] == "PRF7")
    assert (row["was"], row["now"], row["short"], row["shelf"]) == (48, 64, 12, {"COL": 4, "ATL": 14, "DEN": 20})
    # (16 x 210 - 8 x 120) x 2 weeks x 0.90 = 4,320. Partner: 12 x 260 x 2 = 6,240.
    assert p["value"] == 4320
    assert [(o["name"], o["cost"]) for o in p["options"]] == [
        ("Truck from Atlanta", 1400), ("Truck from Denver", 2600), ("Rent it from a partner", 6240)]
    assert p["margin"] == 67.6  # (4,320 - 1,400) / 4,320
    assert p["verdict"] == "approve" and held(p) == {"Extra cost"}


def test_clamps_and_cables_follow_the_fixtures(world):
    new = world.request("R1").plan["new_lines"]
    # 16 heads in, 8 out: 16 clamps and 8 safeties more. Multicable: 64/6 -> 11 was 8, 4/6 -> 1 was 2.
    old = world.orders["SO-4118"].lines
    assert (new["CLMP"] - old["CLMP"], new["SFTY"] - old["SFTY"], new["MULT"] - old["MULT"]) == (16, 8, 2)


def test_an_earlier_load_in_checks_gear_nobody_mentioned(world):
    p = world.request("R5").plan
    row = next(x for x in p["rows"] if x["item"] == "BEM3")
    assert p["prep"] == "2026-03-12" and row["short"] == 6  # 18 of 24 are back by then
    assert p["source"]["partner"] == {"BEM3": 6} and p["cost"] == 900  # cheaper than the 1,400 truck
    assert "Margin" in held(p)


def test_what_cannot_be_supplied_says_how_many_can(world):
    p = world.request("R10").plan
    # Atlanta 48-10, Columbus 40-12-8, Denver 40-8, partner 24.
    assert p["verdict"] == "blocked" and "114 can be found" in p["blocked"]


def test_a_truck_that_would_have_to_leave_today_is_no_option(ask_for):
    p = ask_for("SO-4140", "Add 30 washes").plan  # prep 4 March, Denver is two days away
    denver = [o for o in p["options"] if "Denver" in o["name"]]
    assert denver and all(not o["ok"] and "too soon to book" in o["why_not"] for o in denver)


def test_fixed_rules_hold_whatever_the_limits_are(world):
    world.limits = world.limits.model_copy(update={"max_value": 10**6, "max_cost": 10**6, "min_margin": 0,
                                                   "min_notice": 0})
    for rid, name in (("R4", "Rigging"), ("R6", "Price"), ("R6", "Rules"), ("R7", "Sender"), ("R5", "Margin")):
        p = plan.make(world, world.request(rid))
        assert p["verdict"] == "approve" and name in held(p), rid


def test_limits_change_the_verdict_exactly_at_the_limit(world):
    r = world.request("R1")
    world.limits.max_cost = 1400
    assert plan.make(world, r)["verdict"] == "alone"
    world.limits.max_cost = 1399
    assert plan.make(world, r)["verdict"] == "approve"


def test_taking_off_more_than_there_is_becomes_a_question(ask_for):
    p = ask_for("SO-4118", "Drop 20 beams").plan
    assert p["verdict"] == "ask" and "the order has 12" in p["questions"][0]["text"]


def test_an_undecided_customer_and_an_unread_number_stop_the_agent(ask_for):
    assert held(ask_for("SO-4121", "We might add 2 hazers").plan) == {"Decided"}
    assert held(ask_for("SO-4121", "Add 2 hazers. And 7 of the usual for upstage.").plan) == {"Whole email read"}


def test_the_fingerprint_ignores_bookings_that_do_not_touch_the_plan(world):
    r = world.request("R1")
    before = r.plan["fingerprint"]
    world.bookings.append(Booking(who="x", item="PRF7", depot="DEN", qty=2, start=d(3, 7), end=d(3, 27)))
    assert plan.make(world, r)["fingerprint"] == before
    world.bookings.append(Booking(who="x", item="PRF7", depot="ATL", qty=3, start=d(3, 8), end=d(3, 26)))
    assert plan.make(world, r)["fingerprint"] != before


def test_the_shelf_count_can_be_worked_out_from_what_is_shown(world):
    for rid in ("R1", "R5", "R9", "R10"):
        for row in world.request(rid).plan["rows"]:
            for depot, why in row["why"].items():
                assert why["left"] == row["shelf"][depot]
                assert max(0, why["owns"] - sum(q for _, q in why["out"])) == why["left"]
    row = world.request("R1").plan["rows"][0]
    assert row["why"]["COL"]["owns"] == 72 and row["why"]["COL"]["out"] == [["SO-4118", 48], ["Arena opener", 20]]
