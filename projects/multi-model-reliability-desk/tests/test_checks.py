import pytest

from reliab import checks, engine
from reliab.model import ReliabilityError, parse
from reliab.scenarios import SCENARIOS


def review(sid):
    return engine.review(SCENARIOS[sid].text)


def codes(sid):
    return sorted(f["code"] for f in review(sid)["findings"])


def test_outage_raises_burn_deadline_shared_family_and_three_org_problems():
    assert codes("provider-outage") == sorted(["BURN_PAGE", "CHAIN_DEADLINE", "SHARED_FAMILY", "ORG_NO_LIMIT", "ORG_OVER_LIMIT", "ORG_NOISY"])


def test_burn_rates_are_computed_from_the_series():
    b = review("provider-outage")["budget"]
    assert b["burn_1h"] == 17.0 and b["burn_6h"] == 13.5 and b["used_pct"] == 57.5


def test_page_needs_both_windows_and_a_slow_burn_only_tickets():
    d = parse(SCENARIOS["healthy-service"].text)
    d["traffic"]["errors"][-1] = 1440
    assert [f["code"] for f in checks.burn_alert(d)] == ["BURN_TICKET"]
    d["traffic"]["errors"] = [200] * 24
    assert [f["code"] for f in checks.burn_alert(d)] == ["BURN_TICKET"]


def test_shared_family_is_counted_once():
    d = parse(SCENARIOS["provider-outage"].text)
    assert checks.chain(d)["families"] == 2 and checks.chain(d)["effective_pct"] == 99.995


def test_deadline_fix_picks_the_gentlest_timeouts_that_fit():
    f = next(x for x in review("provider-outage")["findings"] if x["code"] == "CHAIN_DEADLINE")
    assert "1.25 times" in f["fix"] and f["verified"] is True
    assert [p["timeout_ms"] for p in f["patch"][0][1]] == [2250, 2750, 1125]


def test_one_provider_cannot_meet_the_objective_and_the_fix_names_the_needed_availability():
    f = next(x for x in review("single-provider")["findings"] if x["code"] == "CHAIN_AVAILABILITY")
    assert "1 independent provider family give 99.5%" in f["evidence"] and "80.0%" in f["fix"] and f["verified"] is True


def test_org_without_limit_gets_a_capped_limit_and_overage_is_an_action():
    r = {f["code"]: f for f in review("provider-outage")["findings"]}
    assert r["ORG_NO_LIMIT"]["patch"] == [("orgs.0.limit_rpm", 2400)] and r["ORG_NO_LIMIT"]["verified"] is True
    assert r["ORG_OVER_LIMIT"]["kind"] == "action" and r["ORG_NOISY"]["kind"] == "action"


def test_low_budget_is_flagged_without_a_burn():
    assert "BUDGET_LOW" in codes("single-provider") and "BURN_PAGE" not in codes("single-provider")


def test_healthy_service_has_no_findings():
    r = review("healthy-service")
    assert r["ready"] and r["findings"] == []


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_config_fixes_leave_no_config_finding_and_each_is_verified(sid):
    r = review(sid)
    assert r["after"]["config_left"] == []
    assert all(f["verified"] for f in r["findings"] if f["kind"] == "config")
    assert all(f["verified"] is None for f in r["findings"] if f["kind"] == "action")


@pytest.mark.parametrize("bad", ["", "- a", "slo: {target: 99.9, window_days: 30}", "slo: {target: 120, window_days: 30}\ntraffic: {requests_per_hour: 1, errors: [0]}", "{"])
def test_bad_documents_are_refused(bad):
    with pytest.raises(ReliabilityError):
        parse(bad)


def test_error_counts_above_traffic_are_refused():
    d = SCENARIOS["healthy-service"].text.replace("errors: [40,", "errors: [900000,")
    with pytest.raises(ReliabilityError):
        parse(d)
