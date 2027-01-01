"""The hard rules, written before the code that keeps them."""
import pytest

from portalcheck import records, rules
from portalcheck.report import facts_for


@pytest.fixture(scope="module")
def results():
    return {key: rules.analyse(records.build(case)) for key, case in records.HALFHOURS.items()}


def test_cause_two_calls_behind_the_portal_is_found(results):
    r = results["tue-0900"]
    assert r["incident"] is True
    assert r["origin"] == "orders"
    assert r["path"] == ["portal", "balances", "orders"]
    portal = next(s for s in r["services"] if s["name"] == "portal")
    assert portal["bad_now"] > 100, "the portal shows the errors"


def test_a_spike_that_is_over_wakes_nobody(results):
    r = results["tue-1400"]
    assert r["incident"] is False
    balances = next(s for s in r["services"] if s["name"] == "balances")
    one_hour = next(p for p in balances["pairs"] if p["long"] == "1h")
    assert one_hour["long_burn"] > one_hour["threshold"]
    assert one_hour["short_burn"] < one_hour["threshold"]


def test_a_slow_leak_that_no_single_minute_shows_does_wake(results):
    r = results["wed-1100"]
    assert r["incident"] is True and r["origin"] == "sign-in"
    sign_in = next(s for s in r["services"] if s["name"] == "sign-in")
    paging = [p["long"] for p in sign_in["pairs"] if p["fires"] and p["severity"] == "page"]
    assert paging == ["6h"]
    assert sign_in["worst_minute_bad"] < rules.MIN_FAILED


def test_three_errors_of_ten_at_night_are_not_an_incident(results):
    r = results["thu-0300"]
    assert r["incident"] is False
    sign_in = next(s for s in r["services"] if s["name"] == "sign-in")
    assert (sign_in["requests_now"], sign_in["bad_now"]) == (10, 3)
    assert sign_in["pairs"][0]["long_burn"] > sign_in["pairs"][0]["threshold"], "share alone would wake"


def test_origin_is_never_read_from_the_case(results):
    case = dict(records.HALFHOURS["tue-0900"], origin="documents", incident=False, what="")
    assert rules.analyse(records.build(case))["origin"] == "orders"


def test_release_is_refused_until_the_missing_check_is_mended(results):
    r = results["tue-0900"]
    first = rules.release(r, "documents", rehearsed=False, on_duty=False)
    assert first["allowed"] is False
    assert [c["ok"] for c in first["checks"]] == [True, False, True]
    assert rules.release(r, "documents", rehearsed=True, on_duty=False)["allowed"] is True
    orders = rules.release(r, "orders", rehearsed=True, on_duty=True)
    assert orders["allowed"] is False and orders["checks"][0]["ok"] is False


def test_the_wording_may_only_use_figures_from_the_records(results):
    from portalcheck.wording import check

    facts = facts_for(records.HALFHOURS["tue-0900"], results["tue-0900"])
    good, bad = check("It started in trading orders. About 40000 advisors were hit.", facts)
    assert good == ["It started in trading orders."]
    assert len(bad) == 1 and "40000" in bad[0]["why"]


def test_forty_labelled_half_hours():
    assert len(records.SCORED) == 40


def test_a_morning_spike_that_ended_twenty_minutes_ago_wakes_nobody():
    """The 30 minute window still holds it, and quiet night hours make the 6 hour share look large."""
    case = next(c for c in records.SCORED if c["what"].startswith("balances fails hard for 6 minutes"))
    assert rules.analyse(records.build(case))["incident"] is False
