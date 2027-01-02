from decimal import Decimal

import pytest

from stockcheck import check, plan, system, week
from stockcheck.changes import RELEASE
from stockcheck.messages import FINISHED, PICKING, problems

WEEK, WAITING, ITEMS = week.week(), week.waiting(), week.ITEMS


def pick(mid, item, qty, unit=None):
    line = {"ItemNumber": item, "ConsumptionBOMQuantity": Decimal(str(qty))}
    if unit:
        line["BOMUnitSymbol"] = unit
    return {"id": mid, "type": PICKING, "content": {"ProductionOrderNumber": "PO-1", "PickingListLines": [line]}}


def change(no, *rules, statements=(), needs=(), **more):
    return {"no": no, "title": f"change {no}", "owner": "x", "team": "y", "rules": list(rules),
            "statements": list(statements), "needs": list(needs), **more}


def test_every_message_fits_the_published_fields():
    assert (len(WEEK), len(WAITING)) == (320, 14)
    assert [p for m in WEEK + WAITING for p in problems(m)] == []


def test_the_field_check_can_fail():
    bad = pick("m", "OIL-46", 1)
    del bad["content"]["PickingListLines"][0]["ItemNumber"]
    bad["content"]["PickingListLines"][0]["ConsumptionBOMQuantity"] = 1.5
    assert len(problems(bad)) == 2


def test_change_four_is_accepted_and_wrong():
    result = plan.run("go")
    held = [c for c in result["changes"] if c["status"] == "held"]
    assert [c["no"] for c in held] == [4]
    assert held[0]["wrong_messages"] == 38
    assert result["refused"] == 0
    assert result["verdict"].startswith("Hold. Change 4 books the wrong amount of oil in 38 of 320 messages")
    assert "Priya, finance and supply team" in result["verdict"]
    opened = held[0]["opened"]
    assert "42 gallons used; booked as 42 litres" in opened["sentence"]
    assert "117 litres" in opened["sentence"]


def test_every_change_passes_its_own_test():
    assert [check.own_test(c, RELEASE, ITEMS) for c in RELEASE] == [True] * 6


def test_a_wanted_difference_is_not_a_finding():
    result = plan.run("go")
    steel = result["changes"][1]
    assert steel["status"] == "go" and steel["wanted_messages"] == 60
    assert result["differences_without_statements"] > result["unexplained"]


def test_an_untouched_change_is_never_green_by_itself():
    result = plan.run("go")
    returns = result["changes"][4]
    assert returns["status"] == "hand"
    assert "tested by hand by Tomas on Thursday" in returns["line"]
    without_hand_test = [{**c, "hand_test": None} for c in RELEASE]
    again = check.analyse(without_hand_test, ITEMS, WEEK)
    assert again["status"][5] == "needs-hand"


def test_leaving_change_four_out_takes_change_six_with_it():
    result = plan.run("out")
    assert result["included"] == [1, 2, 3, 5]
    assert result["verdict"].startswith("May go with four of six")
    assert result["changes"][3]["status"] == "out" and result["changes"][5]["status"] == "out"
    assert result["unexplained"] == 0


def test_units_first_lets_all_six_go_in_order():
    result = plan.run("units")
    assert result["included"] == [1, 2, 3, 4, 5, 6]
    assert result["verdict"].startswith("All six may go")
    assert result["unexplained"] == 0 and len(result["order"]) == 4


def test_swapping_the_first_two_steps_books_wrongly():
    right = plan.saturday(("sender", "empty", "release", "restart"))
    swapped = plan.saturday(("sender", "release", "empty", "restart"))
    assert right["wrong_waiting"] == 0
    assert swapped["wrong_waiting"] > 0


def test_each_change_says_how_long_it_can_be_taken_back():
    kinds = {c["no"]: c["way_back"]["kind"] for c in plan.run("units")["changes"]}
    assert kinds == {1: "package", 2: "switch", 3: "package", 4: "data", 5: "switch", 6: "switch"}


@pytest.mark.parametrize("message", [pick("m", "OIL-46", 5, "gal"), pick("m", "GRS-EP2", 3), pick("m", "BLT-M16", 0)])
def test_traps_that_must_not_be_found(message):
    assert check.analyse(RELEASE, ITEMS, [message])["unexplained"] == []


def test_the_same_message_twice_and_a_pump_before_its_material_are_not_findings():
    messages = [
        {"id": "a", "type": FINISHED, "content": {"ProductionOrderNumber": "PO-1", "ReportFinishedLines": [
            {"ItemNumber": "PMP-H200", "ReportedGoodQuantity": Decimal(1), "ReportedErrorQuantity": Decimal(1),
             "ErrorCause": "Material"}]}},
        pick("b", "SEAL-90", 2),
        pick("c", "SEAL-90", 2),
    ]
    assert check.analyse(RELEASE, ITEMS, messages)["unexplained"] == []


def test_a_third_decimal_of_rounding_is_never_a_finding():
    three = change(1, ("round", "paint", 3))
    result = check.analyse([three], ITEMS, [pick("m", "PNT-EPX", "1.2345")])
    assert result["unexplained"] == [] and result["status"][1] == "go"
    one = change(1, ("round", "paint", 1))
    assert check.analyse([one], ITEMS, [pick("m", "PNT-EPX", "1.2345")])["status"][1] == "held"


def test_two_changes_harmless_alone_and_wrong_together():
    whole = change(1, ("round", "seal", 0))
    boxes = change(2, ("list_unit", "seal", "box"))
    messages = [pick("m", "SEAL-90", 4, "ea")]
    assert check.analyse([whole], ITEMS, messages)["unexplained"] == []
    assert check.analyse([boxes], ITEMS, messages)["unexplained"] == []
    result = check.analyse([whole, boxes], ITEMS, messages)
    assert result["status"] == {1: "held", 2: "held"} and result["together"] == [(1, 2)]


def test_a_wanted_difference_bigger_than_stated_is_found():
    stated = {"group": "steel plate", "field": "quantity", "factor": "1.02"}
    more = change(1, ("waste", "steel plate", "1.2"), statements=[stated])
    assert check.analyse([more], ITEMS, [pick("m", "PLT-SS", 100)])["status"][1] == "held"


def test_a_refused_message_is_counted_and_books_nothing():
    must = change(1, ("require", "OperationNumber"))
    result = check.analyse([must], ITEMS, [pick("m", "SEAL-90", 2)])
    assert result["refused"] == 1 and result["status"][1] == "held"
    assert system.book_all(system.configure([must], ITEMS), [pick("m", "SEAL-90", 2)])[0].refused


def test_a_change_that_another_needs_is_counted_by_its_own_bookings():
    four = plan.run("units")["changes"][3]
    assert four["status"] == "go" and four["wanted_messages"] == 0
