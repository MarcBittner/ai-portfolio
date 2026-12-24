import pytest

from slareview.contract import Contract, Review
from slareview.decide import decide
from slareview.invoice import audit
from tests.conftest import REVIEW

PEOPLE = """email,kind,last_day
ann@example.com,person,
bob@example.com,person,2026-11-10
cat@example.com,person,2026-10-30
hello@example.com,shared,
dan@example.com,person,
"""
DEVICES = """serial,managed_by,owner,retired_on
MAC1,Jamf,ann@example.com,
WIN1,Intune,bob@example.com,2026-10-12
WIN2,Intune,dan@example.com,
"""
HEAD = "line,kind,item,quantity,unit_price,ref\n"


@pytest.fixture
def check(terms):
    def go(lines, accepted=()):
        result, errors = audit(HEAD + lines, PEOPLE, DEVICES, Contract(**terms), Review(**REVIEW), set(accepted))
        assert errors == []
        return result
    return go


def found(result):
    return [(f["line"], f["kind"], f["amount"]) for f in result["findings"]]


def test_leavers_are_billed_for_their_last_month_and_not_after(check):
    # bob left on 10 November, so November is owed. cat left in October.
    r = check("1,user,ann@example.com,1,100,\n2,user,bob@example.com,1,100,\n3,user,CAT@example.com,1,100,\n")
    assert found(r) == [(3, "left", 100.0)]
    assert (r["invoiced"], r["owed"], r["recurring"]) == (300.0, 200.0, 200.0)


def test_shared_mailboxes_strangers_and_repeats_are_not_owed(check):
    r = check("1,user,hello@example.com,1,100,\n2,user,zed@example.com,1,100,\n"
              "3,user,ann@example.com,1,100,\n4,user,ann@example.com,1,100,\n")
    assert found(r) == [(1, "shared", 100.0), (2, "unknown", 100.0), (4, "repeat", 100.0)]


def test_retired_devices_and_a_rate_above_the_contract(check):
    r = check("1,device,win1,1,10,\n2,device,MAC1,1,12.50,\n3,fixed,Network monitoring,1,560,\n")
    assert found(r) == [(1, "retired", 10.0), (2, "rate", 2.5), (3, "rate", 60.0)]
    assert r["owed"] == 510.0


def test_hours_need_a_work_order_and_stop_at_its_limit(check):
    r = check("1,hours,Office move,3,150,WO-1\n2,hours,More office move,2,150,WO-1\n3,hours,Printer support,2,150,\n")
    # WO-1 allows 4 hours: one of the five is over. Hours are not part of the recurring fee.
    assert found(r) == [(2, "over_order", 150.0), (3, "no_order", 300.0)]
    assert (r["owed"], r["recurring"]) == (600.0, 0.0)


def test_accepting_a_line_makes_it_owed(check):
    first = check("1,user,cat@example.com,1,100,\n")
    again = check("1,user,cat@example.com,1,100,\n", accepted=[first["findings"][0]["id"]])
    assert (again["owed"], again["overbilled"]) == (100.0, 0.0)


def test_what_nobody_covers_is_shown_even_though_it_costs_money(check):
    r = check("1,user,ann@example.com,1,100,\n2,device,MAC1,1,10,\n")
    assert [u["id"] for u in r["uncovered"]] == ["bob@example.com", "dan@example.com", "WIN2"]


INVOICE = {"invoiced": 16000.0, "owed": 15000.0, "overbilled": 1000.0, "recurring": 14000.0}


def advise(terms, met, counted, review=None, **changes):
    rate = {"met": met, "counted": counted}
    contract = Contract(**{**terms, **changes})
    return decide(contract, Review(**{**REVIEW, **(review or {})}), {"response": {"met": 1, "counted": 1},
                                                                     "resolution": rate}, INVOICE)


def test_credit_follows_the_tiers_and_the_border_belongs_to_the_provider(terms):
    # 127 of 142 is 89.4%, 128 of 142 is 90.1%, exactly 90% is not below 90.
    assert advise(terms, 127, 142)["credit"] == 1400.0
    assert advise(terms, 128, 142)["credit"] == 700.0
    assert advise(terms, 90, 100)["credit"] == 700.0
    assert advise(terms, 95, 100)["credit"] == 0.0
    assert advise(terms, 127, 142)["to_next_tier"] == {"tickets": 1, "credit_percent": 5}


def test_a_rate_is_never_rounded_up_over_the_line(terms):
    # 2699 of 2999 is 89.997%.
    a = advise(terms, 2699, 2999)
    assert (a["rate"], a["credit_percent"]) == (89.9, 10)


def test_inside_the_dispute_window_the_money_is_held_back(terms):
    a = advise(terms, 127, 142)
    assert (a["pay_now"], a["claim_later"], a["dispute_by"], a["dispute_days_left"]) == (13600.0, 0.0, "2026-12-16", 9)


def test_after_the_window_the_invoice_is_paid_and_the_money_claimed(terms):
    a = advise(terms, 127, 142, review={"today": "2026-12-17"})
    assert (a["pay_now"], a["claim_later"]) == (16000.0, 2400.0)


def test_the_third_miss_opens_the_exit(terms):
    # August and October missed. The notice date is 31 March minus 90 days: 31 December.
    a = advise(terms, 127, 142)
    assert (a["misses"], a["exit_right"], a["notice_by"]) == (["2026-08", "2026-10", "2026-11"], True, "2026-12-31")
    assert a["action"] == "notice"
    assert advise(terms, 95, 100)["action"] == "watch"
    assert advise(terms, 95, 100)["exit_right"] is False


def test_after_the_notice_date_the_exit_right_is_what_is_left(terms):
    late = {"today": "2027-01-04", "invoice_date": "2026-12-28"}
    assert advise(terms, 127, 142, review=late)["action"] == "exit"
    assert advise(terms, 127, 142, review=late, misses_for_exit=4)["action"] == "improve"


def test_a_miss_older_than_the_window_no_longer_counts(terms):
    old = [{"month": "2026-05", "rate": 80}, {"month": "2026-10", "rate": 94}]
    assert advise(terms, 127, 142, history=old)["misses"] == ["2026-10", "2026-11"]


def test_no_tickets_means_no_rate_and_no_credit(terms):
    contract = Contract(**terms)
    nothing = {"response": {"met": 0, "counted": 0}, "resolution": {"met": 0, "counted": 0}}
    a = decide(contract, Review(**REVIEW), nothing, INVOICE)
    assert (a["rate"], a["credit"], a["misses"]) == (None, 0.0, ["2026-08", "2026-10"])
