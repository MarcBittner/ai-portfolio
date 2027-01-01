"""The rules in a world without doubt. Dates and percentages worked out by hand."""

import pytest
from desk import desk, message, person, plan, table, ticket, usage

from doubtdesk.rules import view


def one(ws, mid="M-1"):
    return next(m for m in view(ws)["messages"] if m["id"] == mid)


def test_a_clean_prospect_gets_the_first_message():
    assert one(desk(people=[person()], messages=[message()]))["status"] == "send"


@pytest.mark.parametrize("status", ["unsubscribed", "bounced", "left"])
def test_a_person_who_cannot_be_written_to_stops_the_message(status):
    m = one(desk(people=[person(status=status)], messages=[message()]))
    assert (m["status"], m["rule"]) == ("no", "person")


def test_a_person_in_no_list_is_not_written_to():
    assert one(desk(messages=[message()]))["rule"] == "person"


def test_a_cold_message_to_a_customer_is_the_wrong_message():
    m = one(desk(people=[person()], billing=[plan()], messages=[message()]))
    assert (m["status"], m["rule"]) == ("no", "fit")


@pytest.mark.parametrize("used, goes", [(39.9, False), (40, True)])
def test_expansion_needs_80_percent_of_the_plan(used, goes):
    ws = desk(people=[person()], billing=[plan()], product=[usage(used)], messages=[message("expand")])
    assert (one(ws)["status"] == "send") is goes


@pytest.mark.parametrize("renews, goes", [("2027-04-12", True), ("2027-04-13", False), ("2027-01-11", False)])
def test_renewal_needs_a_date_within_90_days(renews, goes):
    # 12 January to 12 April 2027: 19 + 28 + 31 + 12 = 90 days
    ws = desk(people=[person()], billing=[plan(renews=renews)], messages=[message("renew")])
    assert (one(ws)["status"] == "send") is goes


def test_an_ended_plan_is_not_a_customer():
    ws = desk(people=[person()], billing=[plan(status="ended")], messages=[message("renew")])
    assert one(ws)["rule"] == "fit"


def test_an_open_deal_goes_to_the_rep_and_an_old_one_does_not():
    crm = {"id": "C-1", "name": "Alder Foods", "domain": "alder.example", "owner": "Jo Hart", "deal_stage": "Proposal"}
    live = one(desk(people=[person()], messages=[message()], crm=[{**crm, "deal_activity": "2026-12-13"}]))
    assert (live["status"], live["owner"]) == ("rep", "Jo Hart")  # 30 days
    old = one(desk(people=[person()], messages=[message()], crm=[{**crm, "deal_activity": "2026-12-12"}]))
    assert old["status"] == "send"


@pytest.mark.parametrize("severity, status, goes",
                         [("P1", "open", False), ("P2", "open", False), ("P3", "open", True), ("P1", "closed", True)])
def test_an_open_p1_or_p2_holds_everything(severity, status, goes):
    ws = desk(people=[person()], billing=[plan()], product=[usage(45)], support=[ticket(severity, status)],
              messages=[message("expand")])
    assert (one(ws)["status"] == "send") is goes


def test_an_overdue_invoice_goes_to_the_rep():
    ws = desk(people=[person()], billing=[plan(overdue_days=12)], product=[usage(45)], messages=[message("expand")])
    assert one(ws)["status"] == "rep"


def test_seven_quiet_days_count_for_the_whole_company():
    other = person(email="bo@alder.example", name="Bo Lim", last_email="2027-01-06")
    m = one(desk(people=[person(), other], messages=[message()]))
    assert (m["status"], m["rule"]) == ("no", "quiet")
    assert "13 January 2027" in m["why"]
    other["last_email"] = "2027-01-05"
    assert one(desk(people=[person(), other], messages=[message()]))["status"] == "send"


def test_one_message_per_company_and_renewal_goes_first():
    ws = desk(people=[person()], billing=[plan(renews="2027-02-01")], product=[usage(45)],
              messages=[message("expand"), message("renew", id="M-2")])
    assert one(ws, "M-2")["status"] == "send"
    assert one(ws, "M-1")["rule"] == "one"


def test_an_address_of_another_company_is_refused():
    ws = desk(people=[person(), person("Birch Labs", "birch.example", email="li@birch.example")],
              messages=[message(email="li@birch.example")])
    assert one(ws)["rule"] == "person"


def test_a_wrong_message_names_the_right_one_and_the_switch_sends_it():
    ws = desk(people=[person()], billing=[plan(renews="2027-02-01")], messages=[message()])
    assert one(ws)["better"] == "renew"
    ws["switches"]["M-1"] = "renew"
    assert (one(ws)["status"], one(ws)["play"]) == ("send", "renew")


def test_a_changed_rule_changes_the_answer():
    rows = {"people": [person()], "billing": [plan()], "product": [usage(45)], "messages": [message("expand")]}
    assert one(desk(**rows))["status"] == "send"
    assert one(desk(rules={"full_percent": 95}, **rows))["status"] == "no"


def test_two_plans_of_one_company_are_added_up():
    ws = desk(people=[person()], billing=[plan(), plan(id="B-2")], product=[usage(45)], messages=[message("expand")])
    assert one(ws)["status"] == "no"  # 45 of 100 TB
    assert "45%" in one(ws)["why"]


def test_bad_tables_name_the_row():
    from doubtdesk.tables import BadInput

    ws = desk(billing=[plan(renews="soon", plan_tb="many")])
    ws["tables"]["crm"] = "id,name\nC-1,Alder"
    with pytest.raises(BadInput) as e:
        view(ws)
    text = " ".join(e.value.problems)
    assert "Billing, row 2: renews" in text and "Billing, row 2: plan_tb" in text and "CRM: the column domain" in text
    ws = desk(messages=[message(), message()])
    with pytest.raises(BadInput, match="M-1"):
        view(ws)


@pytest.mark.parametrize("bad", ["nan", "inf", "-5", "1e400"])
def test_numbers_that_are_no_numbers_are_refused(bad):
    from doubtdesk.tables import BadInput

    with pytest.raises(BadInput):
        view(desk(product=[usage(bad)]))


def test_column_order_and_extra_columns_do_not_matter():
    ws = desk(people=[person()], messages=[message()])
    ws["tables"]["people"] = "Note,Last_Email,status,company,name,email\nx,2026-12-01,ok,Alder,Ana Wu,ANA@alder.example\n"
    assert one(ws)["status"] == "send"
    assert table("people").startswith("email")
