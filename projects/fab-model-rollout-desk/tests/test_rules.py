"""Cases worked out by hand before the rules were written."""
import pytest

from rolloutdesk import rules
from rolloutdesk.rules import HOLD, ON, SILENT, Wafer


def lot(n, bad=False, notebook=1.0, product=None, today=False, setup=False, start=0):
    return [Wafer(f"L{start + i}", setup, bad, notebook, notebook if product is None else product, today)
            for i in range(n)]


def verdict(wafers, **kw):
    settings = {"limit": 10.0, "false_alarm_limit": 2.0, **kw}
    checks = rules.checks(wafers, **settings)
    return rules.decide(checks), {c["id"]: c for c in checks}


GOOD = lot(100)
CAUGHT = lot(14, bad=True, notebook=50, today=True, start=500)


def test_lower_bound_matches_the_closed_forms():
    # No miss in n: the bound is 0.05 ** (1 / n). One catch in one: 5%. No catch: zero.
    assert rules.lower_bound(14, 14) == pytest.approx(0.05 ** (1 / 14))
    assert rules.lower_bound(14, 14) == pytest.approx(0.8074, abs=1e-4)
    assert rules.lower_bound(13, 13) == pytest.approx(0.7942, abs=1e-4)
    assert rules.lower_bound(0, 9) == 0
    assert rules.lower_bound(0, 0) == 0
    # One miss in 22 clears 80%, one in 21 does not: (1-p) tail 0.8**n + n*0.2*0.8**(n-1) crosses 5% there.
    assert 0.8 ** 22 + 22 * 0.2 * 0.8 ** 21 < 0.05 < 0.8 ** 21 + 21 * 0.2 * 0.8 ** 20
    assert rules.lower_bound(21, 22) >= 0.8 > rules.lower_bound(20, 21)


def test_more_bad_wafers_needed():
    assert rules.wafers_needed(5, 5) == 9
    assert rules.wafers_needed(14, 14) == 0
    assert rules.wafers_needed(20, 21) == 1


def test_all_checks_pass_switches_alarms_on():
    decision, by = verdict(GOOD + CAUGHT)
    assert decision == ON
    assert all(c["ok"] for c in by.values())


def test_a_score_that_differs_in_the_product_holds_the_fab():
    quiet = lot(1, bad=True, notebook=50, product=3, start=900)
    decision, by = verdict(GOOD + CAUGHT + quiet)
    assert decision == HOLD
    assert by["same"]["differ"] == 1
    assert by["same"]["quiet"] == 1 and by["same"]["extra"] == 0


def test_score_tolerance_is_a_thousandth_of_the_limit():
    assert verdict(lot(100, product=1.0099) + CAUGHT)[0] == ON
    assert verdict(lot(100, product=1.0101) + CAUGHT)[0] == HOLD


def test_missing_one_wafer_that_todays_limits_catch_is_a_step_back():
    many = lot(40, bad=True, notebook=50, start=500)
    lost = lot(1, bad=True, notebook=2, today=True, start=900)
    decision, by = verdict(GOOD + many + lost)
    assert decision == SILENT
    assert by["proof"]["ok"] and not by["back"]["ok"] and by["back"]["lost"] == 1
    decision, by = verdict(GOOD + many + lost, keep_today=True)
    assert decision == ON and by["back"]["lost"] == 0


def test_keeping_todays_limits_also_keeps_their_false_alarms():
    noisy = lot(3, today=True, start=700)
    assert verdict(lot(97) + noisy + CAUGHT)[0] == ON
    decision, by = verdict(lot(97) + noisy + CAUGHT, keep_today=True)
    assert decision == SILENT and by["false"]["count"] == 3


def test_false_alarms_at_the_limit_pass_and_over_it_fail():
    assert verdict(lot(98) + lot(2, notebook=11, start=700) + CAUGHT)[0] == ON
    assert verdict(lot(97) + lot(3, notebook=11, start=700) + CAUGHT)[0] == SILENT


def test_thirteen_bad_wafers_are_not_enough_proof():
    decision, by = verdict(GOOD + CAUGHT[:13])
    assert decision == SILENT and not by["proof"]["ok"] and by["proof"]["needed"] == 1


def test_wafers_used_to_set_the_model_up_never_count():
    setup = lot(50, bad=True, notebook=50, setup=True, start=800)
    decision, by = verdict(GOOD + CAUGHT[:5] + setup)
    assert by["proof"]["n"] == 5 and decision == SILENT


def test_no_good_wafers_is_not_a_zero_false_alarm_rate():
    decision, by = verdict(CAUGHT)
    assert decision == SILENT and not by["false"]["ok"]


def test_an_old_product_version_holds_the_fab():
    assert verdict(GOOD + CAUGHT, version="7.4")[0] == HOLD
    assert verdict(GOOD + CAUGHT, version="8.0")[0] == ON
    assert verdict(GOOD + CAUGHT, version="10.1")[0] == ON
