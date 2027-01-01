"""The hard rules, each on a small made-up world where the answer is known."""

from datetime import timedelta

import pytest

from shelfdrop import method, scores
from shelfdrop.world import NOW, PREV, PULLED, Item, build

ERRORS = {"block": [0.85, 1.0, 1.15], "week": [0.9, 1.0, 1.1]}


def pair(store, **changes):
    items = [Item(f"x-{n}", store, "x", f"X{n}", 60.0, 10.0) for n in (1, 2)]
    for it in items:
        it.promos = [(NOW - timedelta(w), NOW - timedelta(w - 6), 1.4) for w in (140, 210, 280)]
        for key, value in changes.items():
            setattr(it, key, list(value) if isinstance(value, list) else value)
    return items


def split(items, choice="clean"):
    rows, truth = build("t", items, "test")
    db = method.load(rows)
    method.run(db, choice)
    result = method.results(db, ERRORS)["t"]
    return db, result, {s["key"]: s for s in result["steps"]}, rows, truth


def gap(first, length, kind="empty", share=0.0):
    return [(NOW + timedelta(first), NOW + timedelta(first + length - 1), kind, share)]


def planted(truth):
    return sum(v["lost_usd"] for (_, _, d), v in truth.items() if d >= NOW)


@pytest.mark.parametrize("choice", list(method.CHOICES))
@pytest.mark.parametrize("store", ["online", "chain", "video"])
def test_steps_add_up_to_the_whole_change_to_the_cent(store, choice):
    _, result, _, _, _ = split(pair(store, outages=gap(5, 9)), choice)
    cents = lambda x: round(x * 100)  # noqa: E731
    assert sum(cents(s["usd"]) for s in result["steps"]) == cents(result["after"]) - cents(result["before"])


def test_the_online_store_is_counted_at_the_shoppers_price_not_the_brands():
    db, result, _, rows, _ = split(pair("online"))
    ordered = sum(r[3] for r in rows["online_sales"] if PREV <= r[1] < NOW)
    cost = sum(r[6] for r in rows["online_sales"] if PREV <= r[1] < NOW)
    assert result["comparable_before"] == pytest.approx(ordered, abs=1)
    assert result["before"] == pytest.approx(cost, abs=1) and cost < 0.7 * ordered


def test_canceled_and_refunded_orders_leave_on_the_day_of_the_order():
    db, _, _, rows, _ = split(pair("video"))
    day = PREV + timedelta(3)
    orders = [r for r in rows["video_orders"] if r[1] == day and r[2] == "x-1"][0]
    refunds = sum(r[5] for r in rows["video_refunds"] if r[1] == day and r[3] == "x-1")
    kept, to_come = db.execute("SELECT usd, usd_to_come FROM video_kept WHERE d = ? AND sku = 'x-1'", [day]).fetchone()
    assert kept + to_come == pytest.approx(orders[4] - orders[6] - refunds, abs=0.01)


def test_recent_days_are_not_final_and_expect_more_refunds():
    db, _, _, _, _ = split(pair("video"))
    recent = db.execute("SELECT sum(usd_to_come), bool_and(not_final) FROM video_kept WHERE d > ?",
                        [PULLED - timedelta(12)]).fetchone()
    old = db.execute("SELECT sum(usd_to_come), bool_or(not_final) FROM video_kept WHERE d < ?", [PREV]).fetchone()
    assert recent[0] > 0 and recent[1]
    assert old[0] < recent[0] and not old[1]


@pytest.mark.parametrize("store", ["online", "video"])
def test_an_empty_shelf_is_not_called_weak_demand(store):
    _, result, steps, _, truth = split(pair(store, outages=gap(4, 12)))
    assert scores.name_cause(result) == "shelf"
    assert -steps["shelf"]["usd"] == pytest.approx(planted(truth), rel=0.25)
    assert abs(steps["demand"]["usd"]) < 0.2 * -steps["shelf"]["usd"]


def test_reserved_units_cannot_be_bought():
    db, _, steps, _, _ = split(pair("video", outages=gap(4, 12, "reserved")))
    assert db.execute("SELECT count(*) FROM day WHERE state = 'empty' AND d >= ?", [NOW]).fetchone()[0] == 24
    assert steps["shelf"]["usd"] < 0


def test_a_part_empty_shelf_in_the_chain_counts_in_part():
    _, _, steps, _, truth = split(pair("chain", outages=gap(4, 14, "partial", 0.4)))
    assert -steps["shelf"]["usd"] == pytest.approx(planted(truth), rel=0.3)


def test_shoppers_who_took_the_other_size_are_not_counted_as_lost():
    items = pair("online", switch=0.6, wait=0.0)
    items[0].outages = gap(4, 14)
    db, _, _, _, truth = split(items)
    missing, switched, lost = db.execute("SELECT usd_missing, usd_switched, usd_lost FROM lost "
                                         "WHERE period = 'now' AND sku = 'x-1'").fetchone()
    assert switched > 0.35 * missing
    assert lost == pytest.approx(planted(truth), rel=0.3)


def test_a_real_fall_in_demand_is_demand():
    _, result, steps, _, _ = split(pair("chain", shifts=[(NOW, 0.7)]))
    assert scores.name_cause(result) == "demand"
    assert abs(steps["shelf"]["usd"]) < 100


@pytest.mark.parametrize(("changes", "why"), [
    ({"no_stock_file": True, "outages": gap(5, 9)}, "stock_file"),
    ({"launched": PREV - timedelta(6), "promos": []}, "young"),
    ({"outages": gap(6, 12, "soldout"), "promos": [(NOW + timedelta(6), NOW + timedelta(17), 1.5)]}, "same_days"),
])
def test_what_cannot_be_measured_is_said_and_never_folded_into_demand(changes, why):
    items = pair("online")
    for it in items:
        for key, value in changes.items():
            setattr(it, key, value)
    _, result, steps, _, _ = split(items)
    assert {p["why"] for p in result["parts"]} == {why}
    assert steps["demand"]["usd"] == 0 and steps["shelf"]["usd"] == 0
    assert steps["cannot"]["usd"] != 0
    assert scores.name_cause(result) == "cannot"


def test_a_product_launched_this_summer_has_no_last_year():
    _, result, _, _, _ = split(pair("online", launched=NOW - timedelta(150), promos=[]), "lastyear")
    assert {p["why"] for p in result["parts"]} == {"young"}
    _, recent, _, _, _ = split(pair("online", launched=NOW - timedelta(150), promos=[]), "clean")
    assert {p["why"] for p in recent["parts"]} == {None}
