import copy
import inspect

import pytest

from haulplan import board, check, search, usual, yard

DAY = board.prepared()
PLAN = board.shown("none")["plan"]
CARS = {c["id"]: c for c in DAY["cars"]}


def on_plan(plan):
    return {stock for truck in plan for stock in truck["places"].values()}


def problems(plan):
    return " ".join(check.check(DAY, plan)["problems"])


def changed(truck, place, stock):
    plan = copy.deepcopy(PLAN)
    plan[truck]["places"][place] = stock
    return plan


def test_the_checker_shares_no_code_with_the_planner():
    source = inspect.getsource(check)
    assert "from ." not in source and "haulplan" not in source


def test_the_checker_takes_34000_and_refuses_one_pound_more(monkeypatch):
    made = {"date": "2027-01-04", "trucks": [{"id": 1, "ready": True}],
            "dealers": {"D": {"direction": "North", "miles": 10, "open": True}},
            "cars": [{"id": "a", "kind": "tall van", "dealer": "D", "promised": "2027-01-04"}]}
    plan = [{"truck": 1, "places": {"9": "a"}}]
    monkeypatch.setitem(check.TRUCK["empty"], "rear", 34000 - 5300)
    assert check.check(made, plan)["problems"] == []
    monkeypatch.setitem(check.TRUCK["empty"], "rear", 34000 - 5299)
    assert check.check(made, plan)["problems"] == ["Truck 1: the rear axles carry 1 pounds too much."]


def test_two_cars_for_one_dealer_may_leave_in_either_order():
    made = {"date": "2027-01-04", "trucks": [{"id": 1, "ready": True}],
            "dealers": {"D": {"direction": "North", "miles": 10, "open": True}},
            "cars": [{"id": i, "kind": "family car", "dealer": "D", "promised": "2027-01-04"} for i in "ab"]}
    for first, second in (("a", "b"), ("b", "a")):
        assert check.check(made, [{"truck": 1, "places": {"8": first, "9": second}}])["problems"] == []


def test_a_late_car_on_hold_is_never_planned():
    held = [c for c in DAY["cars"] if c["hold"] and c["promised"] < DAY["date"]]
    assert held
    for choice in ("none", "small", "pickup", "van"):
        assert not on_plan(board.shown(choice)["plan"]) & {c["id"] for c in held}
    assert "on hold" in problems(changed(0, "4", held[0]["id"]))
    theirs, _, _ = usual.plan(DAY, board.PARTS, board.TRUCK)
    assert not on_plan(theirs) & {c["id"] for c in held}


def test_a_car_promised_yesterday_counts_as_late_if_left_and_is_first_in_the_usual_line():
    old = next(c for c in DAY["cars"] if c["promised"] == "2027-01-03" and not c["hold"])
    assert old["id"] in check.check(DAY, [])["late"]
    assert yard.late_days(DAY, old) == 2
    line = usual._line(DAY)
    assert [c["promised"] for c in line] == sorted(c["promised"] for c in line)


def test_a_dealer_that_takes_nothing_today():
    car = next(c for c in DAY["cars"] if not DAY["dealers"][c["dealer"]]["open"])
    assert car["id"] not in on_plan(PLAN)
    assert "takes no delivery today" in problems(changed(0, "4", car["id"]))


def test_the_truck_in_the_workshop():
    assert 7 not in [t["truck"] for t in PLAN]
    assert "Truck 7 is not ready" in problems([*PLAN, {"truck": 7, "places": {}}])


def test_the_same_car_asked_for_twice():
    twice = PLAN[0]["places"]["1"]
    assert f"Car {twice} is in the plan twice" in problems(changed(1, "4", twice))


def test_an_unknown_car_number():
    assert "there is no car Y-999" in problems(changed(0, "4", "Y-999"))
    with pytest.raises(board.Refused, match="no car Y-999"):
        board.sheets("none", changed(0, "4", "Y-999"))


def test_a_car_behind_a_later_dealers_car_is_found():
    made = {"date": "2027-01-04", "trucks": [{"id": 1, "ready": True}],
            "dealers": {d: {"direction": "North", "miles": m, "open": True} for d, m in (("near", 10), ("far", 90))},
            "cars": [{"id": i, "kind": "family car", "dealer": i, "promised": "2027-01-04"} for i in ("near", "far")]}
    assert "stuck behind" in problems_of(made, {"8": "near", "9": "far"})
    assert problems_of(made, {"8": "far", "9": "near"}) == ""


def problems_of(made, places):
    return " ".join(check.check(made, [{"truck": 1, "places": places}])["problems"])


def test_every_saved_plan_passes_the_checker():
    for path in (search.DATA / "days").glob("*.json"):
        saved = yard.load(f"days/{path.name}")
        if "yard" in saved:
            made = saved["yard"]
        else:
            made = board.yard_for("none" if path.stem == "day" else path.stem)
        assert check.check(made, saved["plan"])["problems"] == [], path.name


def test_the_usual_way_keeps_every_rule_on_every_practice_day():
    for path in (search.DATA / "days").glob("practice_*.json"):
        made = yard.load(f"days/{path.name}")["yard"]
        theirs, loads, refused = usual.plan(made, board.PARTS, board.TRUCK)
        assert check.check(made, theirs)["problems"] == [], path.name
        assert 0 <= refused <= loads <= 6
