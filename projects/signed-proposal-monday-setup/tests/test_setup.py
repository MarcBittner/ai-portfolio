import json

import pytest

from mondaysetup.count import KEY, run_count
from mondaysetup.facts import load_proposal, verify
from mondaysetup.setup import set_up


def statuses(result):
    return {name: part["status"] for name, part in result["parts"].items()}


def test_the_food_bank_waits_only_for_its_mailbox():
    r = set_up("d1-food-bank")
    assert statuses(r) == {"contract": "ready", "invoices": "ready", "mailbox": "waits", "folder": "ready"}
    assert r["headline"] == (
        "Three of four are ready; the mailbox waits for Dana, since the proposal names no person at the client."
    )
    assert r["parts"]["mailbox"]["commands"] == []


def test_two_fees_stop_the_invoices_and_nothing_else():
    r = set_up("d4-choir")
    assert statuses(r) == {"contract": "ready", "invoices": "waits", "mailbox": "ready", "folder": "ready"}
    inv = r["parts"]["invoices"]
    assert "$1,200.00" in inv["question"] and "$1,350.00" in inv["question"]
    assert inv["rows"] == [] and inv["commands"] == [] and len(inv["quotes"]) == 2


def test_the_visitor_settles_the_fee_and_the_invoices_appear_marked():
    r = set_up("d4-choir", {"monthly_fee": "1350"})
    assert statuses(r)["invoices"] == "ready"
    assert r["parts"]["invoices"]["total"] == "16200.00"
    assert "invoices" in r["changed"]


def test_the_shelter_folder_plan_is_refused_until_the_person_is_replaced():
    r = set_up("d3-shelter")
    assert statuses(r)["folder"] == "refused" and r["parts"]["folder"]["commands"] == []
    r = set_up("d3-shelter", {"replace": {"out": "Andre", "in": "Jonah"}})
    assert statuses(r)["folder"] == "ready"
    assert "Jonah" in r["parts"]["folder"]["may_open"] and "Andre" not in r["parts"]["folder"]["may_open"]
    assert "folder:Jonah" in r["changed"] and "folder:Andre" in r["changed"]


def test_a_new_start_date_moves_invoices_dates_and_marks_them():
    before = set_up("d1-food-bank")
    after = set_up("d1-food-bank", {"start_date": "2027-03-16"})
    assert after["parts"]["contract"]["end"] == "2028-02-29"
    assert after["parts"]["contract"]["last_notice_day"] == "2027-12-31"
    assert after["parts"]["invoices"]["rows"][0]["date"] == "2027-03-16"
    assert before["parts"]["contract"]["end"] != after["parts"]["contract"]["end"]
    assert {"contract:end", "invoice:1"} <= set(after["changed"])


def test_a_fact_without_its_sentence_counts_as_missing():
    text = load_proposal("d1-food-bank")
    facts = {"notice_days": {"value": 60, "quote": "Notice is sixty days, 60."}, "invoice_day": {"value": 1}}
    assert verify(facts, text)["notice_days"] is None
    assert verify(facts, text)["invoice_day"] is None


def test_a_number_that_is_not_in_its_sentence_counts_as_missing():
    text = load_proposal("d1-food-bank")
    facts = {"monthly_fee_table": {"value": 2500, "quote": "Monthly service fee         $2,400"}}
    assert verify(facts, text)["monthly_fee_table"] is None


def test_forty_proposals_none_wrong():
    count = run_count()
    assert (count["proposals"], count["traps"], count["wrong"]) == (40, 14, 0), count["wrong_ids"]
    assert count["untouched"] + count["stopped"] == 40
    assert count["now_minutes"] < count["hand_minutes"]


def test_the_count_can_say_wrong(monkeypatch):
    key = json.loads(KEY.read_text())
    key["p01"]["total"] = "1.00"
    assert run_count(key)["wrong_ids"] == ["p01"]


@pytest.mark.parametrize("change", [{"monthly_fee": "0"}, {"replace": {"out": "Nobody", "in": "Priya"}}])
def test_a_change_that_cannot_be_made_is_said(change):
    with pytest.raises(ValueError):
        set_up("d1-food-bank", change)
