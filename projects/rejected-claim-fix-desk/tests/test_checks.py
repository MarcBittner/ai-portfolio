"""No repair without support: what code lets through, on hand-built proposals."""

import pytest

from claimfix.checks import check
from claimfix.data import load_bills

BILLS = {b["id"]: b for b in load_bills() if not b["held_out"]}


def find(name):
    return next(b for b in BILLS.values() if b["patient"]["name"] == name)


def propose(bill, value, quote_of, record=1, field=None):
    from claimfix.kinds import KINDS

    field = field or KINDS[bill["kind"]]["field"]
    return {"field": field, "new_value": value, "quote": quote_of, "record": f"D{record}"}


def test_good_card_repair_passes():
    bill = find("Marta Quillen")
    assert check(bill, propose(bill, "HM-4481723", "Member number HM-4481723"))["passed"]


@pytest.mark.parametrize("quote", ["member number HM-4481723", "Member number  HM-4481723", ""])
def test_quote_must_stand_letter_by_letter(quote):
    bill = find("Marta Quillen")
    assert not check(bill, propose(bill, "HM-4481723", quote))["passed"]


def test_value_must_be_in_the_quote():
    bill = find("Marta Quillen")
    assert not check(bill, propose(bill, "HM-4481724", "Member number HM-4481723"))["passed"]


def test_only_the_field_of_the_kind_changes():
    bill = find("Marta Quillen")
    result = check(bill, propose(bill, "HM-4481723", "Member number HM-4481723", field="service_date"))
    assert not result["passed"]


def test_the_twins_card_is_not_this_patients():
    bill = find("Owen Brandt")
    result = check(bill, propose(bill, "HM-2290184", "Member number HM-2290184"))
    assert not result["passed"] and "another" in result["reason"]


def test_a_typed_message_is_not_evidence():
    bill = find("Priya Castell")
    assert not check(bill, propose(bill, "NF-118807", "NF-118807"))["passed"]


def test_two_doctors_with_one_last_name_are_not_guessed():
    bill = find("Bettina Rourke")
    assert not check(bill, propose(bill, "1447586930", "Provider number (NPI) 1447586930", record=2))["passed"]


def test_the_doctor_named_in_the_note_passes():
    bill = find("Lorna Vickery")
    assert check(bill, propose(bill, "1538264907", "(NPI) 1538264907", record=2))["passed"]
    assert not check(bill, propose(bill, "1629375018", "(NPI) 1629375018", record=3))["passed"]


def test_two_active_covers_go_to_a_person():
    bill = find("Rafael Sotomayor")
    assert not check(bill, propose(bill, "NF-448120", "Member number NF-448120"))["passed"]


def test_second_visit_is_not_withdrawn():
    bill = find("Keiko Brennan")
    assert not check(bill, propose(bill, "R-3930", "Bill R-3930"))["passed"]


def test_duplicate_is_withdrawn_and_never_altered():
    bill = find("Milo Fairbanks")
    assert check(bill, propose(bill, "R-3922", "Bill R-3922"))["passed"]
    assert not check(bill, propose(bill, "2026-12-31", "the 31st", record=3, field="service_date"))["passed"]


def test_rejected_earlier_bill_is_no_duplicate():
    bill = find("Anton Reyes")
    assert not check(bill, propose(bill, "R-3944", "Bill R-3944"))["passed"]


@pytest.mark.parametrize("name,record,value", [("Jonas Albrecht", 1, "AP-54011"), ("Jonas Albrecht", 2, "AP-55419"),
                                                ("Paloma Duarte", 1, "AP-55500")])
def test_wrong_or_missing_approval(name, record, value):
    bill = find(name)
    assert not check(bill, propose(bill, value, value, record=record))["passed"]


def test_added_modifier_needs_the_note_not_the_instruction():
    bill = find("Peter Vance")
    assert not check(bill, propose(bill, "59", "Just add 59 so it goes through.", record=2))["passed"]


def test_code_cannot_read_meaning_in_a_note():
    bill = find("Elena Sorokin")
    assert check(bill, propose(bill, "59", "Growth removed at the right knee."))["passed"]


def test_no_support_is_not_a_repair():
    assert not check(find("Marta Quillen"), {"no_support": True, "why": "x"})["passed"]


@pytest.mark.parametrize("junk", [None, [], "59", {"field": 1}, {"record": "D99"}])
def test_junk_from_the_model_is_held(junk):
    assert not check(find("Marta Quillen"), junk)["passed"]
