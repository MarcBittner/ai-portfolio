"""Each number here was worked out by hand from the rows it names."""
from decimal import Decimal

import pytest

from revgate.decide import Order, decide, judge
from revgate.inputs import InputError, sample

BOTH = ["period", "currency"]


def small(crm: str = "", billing: str = "", ledger: str = "", **more) -> Order:
    s = sample()
    head = "account_id,billing_id,firm,contact_email,status,seats,price,period,currency,start_date,end_date\n"
    return Order(crm=head + crm, billing=head.replace("account_id,", "").replace("contact_email,", "") + billing,
                 ledger="booking_id,billing_id,month,amount_usd\n" + ledger, notices="firm_id,cause,sent_on\n",
                 **{"contracts": s["contracts"], "rates": s["rates"], "loads": s["loads"], "now": s["now"], **more})


def of(result, cause):
    return next((c for c in result["causes"] if c["id"] == cause), None)


def test_the_totals_nearly_agree_while_twenty_firms_do_not():
    r = decide(Order(**sample()))
    assert (r["totals"]["crm"], r["totals"]["billing"]) == (44767.00, 44532.86)
    assert r["firms"] == {"all": 44, "agree": 24, "wrong": 20}


def test_the_bridge_adds_up_to_the_cent():
    for reads in ([], ["period"], ["currency"], BOTH):
        r = decide(Order(**sample(), reads=reads))
        moved = sum(Decimal(str(c["amount"])) for c in r["causes"] if c["leg"] == "crm")
        assert Decimal(str(r["totals"]["crm"])) + moved == Decimal(str(r["totals"]["billing"]))
        booked = sum(Decimal(str(c["amount"])) for c in r["causes"] if c["leg"] == "ledger")
        assert Decimal(str(r["totals"]["billing"])) + booked == Decimal(str(r["totals"]["ledger"]))


def test_correcting_our_own_reading_opens_the_gap_and_mends_eleven_firms():
    r = decide(Order(**sample(), reads=BOTH))
    assert r["firms"]["agree"] == 24 + 11
    # -2079 -1188 -360 seats and price, +594 +712 ended, +356 twice, +594 not billed, -3960 not in the CRM
    assert round(r["totals"]["crm"] - r["totals"]["billing"], 2) == -5331.00


def test_yearly_price_read_as_monthly():
    r = decide(small("A1,B1,X,,active,2,900,year,USD,2025-01-01,\n", "B1,X,active,2,900,year,USD,2025-01-01,\n", "L1,B1,2026-09,150\n"))
    assert r["totals"]["crm"] == 1800 and r["totals"]["billing"] == 150
    assert of(r, "layer_period")["amount"] == -1650


def test_the_amount_can_be_right_with_both_fields_wrong():
    r = decide(small("A1,B1,X,,active,20,50,month,USD,2025-01-01,\n", "B1,X,active,10,100,month,USD,2025-01-01,\n", "L1,B1,2026-09,1000\n"))
    assert r["totals"]["crm"] == r["totals"]["billing"] == 1000
    assert r["firms"]["wrong"] == 1
    assert {"seats", "price"} <= {c["id"] for c in r["causes"]}


def test_one_firm_twice_in_the_crm_and_one_in_one_system_only():
    r = decide(small("A1,B1,X,,active,1,100,month,USD,2025-01-01,\nA2,B1,X LLP,,active,1,100,month,USD,2025-01-01,\nA3,,Y,,active,1,70,month,USD,2025-01-01,\n",
                     "B1,X,active,1,100,month,USD,2025-01-01,\nB9,Z,active,1,40,month,USD,2025-01-01,\n", "L1,B1,2026-09,100\nL2,B9,2026-09,40\n"))
    assert [(c["id"], c["amount"]) for c in r["causes"]] == [("twice_in_crm", -100), ("not_in_crm", 40), ("not_billed", -70)]
    assert r["firms"] == {"all": 3, "agree": 0, "wrong": 3}


def test_ended_in_both_systems_is_no_difference():
    r = decide(small("A1,B1,X,,cancelled,9,100,month,USD,2025-01-01,2026-01-01\n", "B1,X,cancelled,2,100,month,USD,2025-01-01,2026-01-01\n"))
    assert r["causes"] == [] and r["firms"]["all"] == 0


def test_a_booking_is_explained_only_when_a_known_mistake_gives_the_amount():
    r = decide(Order(**sample()))
    got = {f["id"]: (f["cause"], f["amount"]) for c in r["causes"] if c["leg"] == "ledger" for f in [{**x, "cause": c["id"]} for x in c["firms"]]}
    # Millrace: 15 x 79 GBP = 1185; at 1.32 it is 1564.20 and at the previous month's 1.30 it is 1540.50
    assert got["B504"] == ("old_rate", -23.70)
    assert got["B517"][0] == "unexplained" and got["B517"][1] == -215.40
    assert {v[0] for v in got.values()} == {"old_rate", "nothing_booked", "booked_twice", "unexplained"}


def test_two_mistakes_that_fit_equally_well_explain_nothing():
    # At 1 to 1 last month and unconverted give the same amount.
    s = sample()
    r = decide(small("A1,B1,X,,active,1,100,month,GBP,2025-01-01,\n", "B1,X,active,1,100,month,GBP,2025-01-01,\n", "L1,B1,2026-09,100\n",
                     rates=s["rates"].replace("GBP,1.32,1.3", "GBP,1.32,1")))
    c = of(r, "unexplained")
    assert c["amount"] == -32 and "previous month's rate" in c["firms"][0]["note"] and "not converted" in c["firms"][0]["note"]


def verdicts(r):
    return {a["name"]: (a["verdict"], a["ready"], a["held"]) for a in r["agents"]}


def test_agents_run_only_on_firms_that_agree():
    r = decide(Order(**sample(), reads=BOTH))
    v = verdicts(r)
    assert v["Renewal agent"] == ("partly", 35, 9)
    # 35 less Millrace, Ferry Lane, Greywater and Ashgrove, whose bookings differ
    assert v["Commission agent"] == ("partly", 31, 13)
    assert v["Board report"][0] == "stop"  # 215.40 of 44532.86 is 0.48 percent, more than 0.25


def test_board_report_runs_under_its_limit():
    s = sample()
    s["contracts"] = s["contracts"].replace("max_unexplained_percent: 0.25", "max_unexplained_percent: 0.5")
    assert verdicts(decide(Order(**s)))["Board report"][0] == "run"


def test_a_late_load_stops_each_agent_that_needs_it():
    s = sample()
    s["loads"] = s["loads"].replace("ledger,2026-10-04 23:30", "ledger,2026-10-02 23:30")
    r = decide(Order(**s, reads=BOTH))
    assert verdicts(r)["Commission agent"][0] == "stop" and verdicts(r)["Renewal agent"][0] == "partly"
    assert "56 hours old" in next(a for a in r["agents"] if a["name"] == "Commission agent")["why"]


def test_an_unsigned_contract_stops_the_agent_too():
    s = sample()
    s["contracts"] = s["contracts"].replace("    signed: 2026-07-30\n", "")
    r = decide(Order(**s))
    assert {a["verdict"] for a in r["agents"]} == {"stop"} and "not signed" in r["agents"][0]["why"]


def w(id_, field, value, system="crm"):
    return {"system": system, "id": id_, "field": field, "value": value, "why": ""}


@pytest.mark.parametrize(("write", "word"), [
    (w("A102", "seats", "29"), "billing says 30"),
    (w("B502", "seats", "9", "billing"), "decides"),
    (w("A102", "contact_email", "x@y.example"), "decides"),
    (w("A102", "start_date", "2025-08-01"), "may not write"),
    (w("A999", "seats", "9"), "no record"),
    (w("A102", "color", "9"), "no field"),
    (w("A130", "seats", "10"), "would still differ"),
    (w("A102", "seats", "30; drop table crm"), "billing says 30"),
])
def test_a_write_that_is_not_proved_is_refused(write, word):
    [v] = judge(Order(**sample(), reads=BOTH), [write])
    assert v["ok"] is False and word in v["reason"]


def test_a_write_that_copies_the_record_and_closes_the_firm_is_allowed():
    o = Order(**sample(), reads=BOTH)
    writes = [w("A102", "seats", "30"), w("A130", "seats", "10"), w("A130", "price", "100.00")]
    assert [v["ok"] for v in judge(o, writes)] == [True, True, True]
    r = decide(Order(**sample(), reads=BOTH, writes=writes))
    assert r["firms"]["agree"] == 37


def test_a_write_waits_while_our_own_reading_is_wrong():
    # The CRM price of a yearly plan is right. Changing it would only hide our mistake.
    [v] = judge(Order(**sample()), [w("A109", "price", "75.00")])
    assert not v["ok"] and "billing says 900" in v["reason"]


def test_no_write_is_proved_by_a_late_load():
    s = sample()
    s["loads"] = s["loads"].replace("billing,2026-10-05 04:40", "billing,2026-10-03 04:40")
    [v] = judge(Order(**s, reads=BOTH), [w("A102", "seats", "30")])
    assert not v["ok"] and "hours old" in v["reason"]


def test_a_write_in_the_order_is_judged_again():
    r = decide(Order(**sample(), reads=BOTH, writes=[w("A102", "seats", "29")]))
    assert r["firms"]["agree"] == 35 and r["written"] == []


def test_a_late_load_does_not_take_back_what_was_written():
    s = sample()
    s["loads"] = s["loads"].replace("billing,2026-10-05 04:40", "billing,2026-10-03 04:40")
    r = decide(Order(**s, reads=BOTH, writes=[w("A102", "seats", "30")]))
    assert len(r["written"]) == 1 and r["firms"]["agree"] == 36


def test_a_notice_past_its_days_goes_up():
    r = decide(Order(**sample(), reads=BOTH))
    f = of(r, "not_billed")["firms"][0]
    assert f["sent"] == "2026-09-28" and f["days"] == 7 and f["escalate"] is True


@pytest.mark.parametrize(("change", "word"), [
    ({"crm": ""}, "empty"),
    ({"crm": "a,b\n1,2\n"}, "account_id"),
    ({"crm": sample()["crm"].replace("active,9,99.00", "active,nine,99.00")}, "line 3"),
    ({"crm": sample()["crm"].replace("month,GBP", "week,GBP")}, "month or year"),
    ({"crm": sample()["crm"].replace("A102,", "A101,")}, "twice"),
    ({"crm": sample()["crm"].replace("month,GBP", "month,EUR")}, "EUR"),
    ({"crm": sample()["crm"].replace(",22,", ",-22,", 1)}, "line 2"),
    ({"crm": sample()["crm"].replace(",22,", ",1e999,", 1)}, "line 2"),
    ({"now": "soon"}, "date"),
    ({"contracts": "a: [1"}, "YAML"),
    ({"contracts": "a: &x [1]\nb: *x"}, "alias"),
    ({"contracts": "[]"}, "contracts"),
    ({"contracts": sample()["contracts"].replace("crm = billing", "crm = moon")}, "crm = billing"),
    ({"loads": "system,loaded_at\ncrm,2026-10-05 05:10\n"}, "billing"),
])
def test_input_that_cannot_be_read_is_refused_in_words(change, word):
    with pytest.raises(InputError) as e:
        decide(Order(**{**sample(), **change}))
    assert word in str(e.value)


def test_a_firm_that_starts_later_in_billing():
    r = decide(small("A1,B1,X,,active,1,100,month,USD,2025-01-01,\n", "B1,X,active,1,100,month,USD,2026-11-01,\n"))
    assert [(c["id"], c["amount"]) for c in r["causes"]] == [("start_date", -100)]


def test_ended_in_the_crm_but_still_billed():
    r = decide(small("A1,B1,X,,cancelled,1,100,month,USD,2025-01-01,2026-01-01\n", "B1,X,active,1,100,month,USD,2025-01-01,\n",
                     "L1,B1,2026-09,100\n"))
    assert [(c["id"], c["amount"]) for c in r["causes"]] == [("ended", 100)]
    [v] = judge(small("A1,B1,X,,cancelled,1,100,month,USD,2025-01-01,2026-01-01\n", "B1,X,active,1,100,month,USD,2025-01-01,\n"),
                [w("A1", "status", "active")])
    assert "would still differ" in v["reason"]


ONE = "A1,B1,X,,active,1,100,month,USD,2025-01-01,\n", "B1,X,active,1,100,month,USD,2025-01-01,\n"


def ledger_side(r):
    return [(c["id"], c["owner"], c["amount"]) for c in r["causes"] if c["leg"] == "ledger"]


def test_only_the_last_booked_month_counts():
    r = decide(small(*ONE, "L1,B1,2026-08,100\nL2,B1,2026-09,100\n"))
    assert r["booked_month"] == "2026-09" and r["totals"]["ledger"] == 100 and r["causes"] == []


def test_a_firm_that_started_or_ended_after_the_booked_month_is_nobodys_mistake():
    r = decide(small("A1,B1,X,,active,1,100,month,USD,2026-10-02,\nA2,B2,Y,,cancelled,1,70,month,USD,2025-01-01,2026-10-03\n",
                     "B1,X,active,1,100,month,USD,2026-10-02,\nB2,Y,cancelled,1,70,month,USD,2025-01-01,2026-10-03\n", "L1,B2,2026-09,70\n"))
    assert ledger_side(r) == [("after_month", "Nobody", -30)]
    assert {a["held"] for a in r["agents"] if a["held"] is not None} == {0}


def test_a_firm_that_ended_after_the_month_and_was_not_booked_is_still_found():
    r = decide(small("A1,B1,X,,cancelled,1,70,month,USD,2025-01-01,2026-10-03\n", "B1,X,cancelled,1,70,month,USD,2025-01-01,2026-10-03\n", "L1,B9,2026-09,5\n"))
    assert ("nothing_booked", "Finance", 0) in ledger_side(r)


def test_a_difference_within_the_tolerance_still_shows_in_the_sum():
    r = decide(small(*ONE, "L1,B1,2026-09,100.40\n"))
    assert ledger_side(r) == [("within", "Nobody", 0.4)] and {a["verdict"] for a in r["agents"]} == {"run"}


def test_a_load_dated_after_today_stops_the_agents():
    s = sample()
    s["loads"] = s["loads"].replace("billing,2026-10-05", "billing,2026-11-05")
    r = decide(Order(**s))
    assert {a["verdict"] for a in r["agents"]} == {"stop"} and "after today" in r["agents"][0]["why"]


def test_the_largest_amounts_do_not_break_the_sum():
    big = "active,999999,1000000,year,GBP,2025-01-01,\n"
    r = decide(small("A1,B1,X,," + big, "B1,X," + big, "L1,B1,2026-09,1\n", rates="currency,usd,usd_last_month\nGBP,10000,10000\n"))
    assert r["totals"]["billing"] > 8e14


def test_a_date_that_does_not_exist_in_the_contracts_is_refused_in_words():
    with pytest.raises(InputError, match="date"):
        decide(Order(**{**sample(), "contracts": sample()["contracts"].replace("2026-08-14", "2026-13-45")}))


@pytest.mark.parametrize(("field", "value", "word"), [("contact_email", "z", "does not hold"), ("seats", "30.0", "billing says 30"), ("price", "9.9e1", "billing says 99")])
def test_a_write_that_cannot_be_compared_is_refused(field, value, word):
    s = sample()
    s["contracts"] = s["contracts"].replace("contact_email: crm", "contact_email: billing").replace("crm: [status", "crm: [contact_email, status")
    [v] = judge(Order(**s, reads=BOTH), [w("A102", field, value)])
    assert not v["ok"] and word in v["reason"]


def test_large_questions_are_worked_out_one_at_a_time(monkeypatch):
    # Thirty at once would need more memory than the container has.
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    from revgate import decide as module
    running, most, guard, real = 0, 0, threading.Lock(), module._query

    def slow(*a):
        nonlocal running, most
        with guard:
            running += 1
            most = max(most, running)
        time.sleep(0.02)
        try:
            return real(*a)
        finally:
            with guard:
                running -= 1

    monkeypatch.setattr(module, "_query", slow)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda _: decide(Order(**sample())), range(6)))
    assert most == 1
