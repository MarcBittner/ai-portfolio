import pytest

from retrievalgate.estimate import Estimate
from retrievalgate.verdict import decide, pick


def lift(value, half):
    return Estimate(value, half / 1.96)


def test_three_answers():
    assert decide(lift(0.08, 0.05), 28, 0.03, 0.02).answer == "test"
    assert decide(lift(-0.19, 0.17), 28, 0.03, 0.02).answer == "stop"      # top of the range is -2%
    assert decide(lift(-0.12, 0.22), 28, 0.03, 0.02).answer == "wait"      # top of the range is +10%


def test_a_likely_gain_that_may_still_hurt_people_waits():
    d = decide(lift(0.08, 0.12), 28, 0.03, 0.02)
    assert d.answer == "wait"
    # The half width must shrink from 0.12 to 0.10: 28 * 1.44 = 40.3 days
    assert d.days_needed == 41
    assert decide(lift(0.08, 0.12), 28, 0.03, 0.05).answer == "test"       # accept more risk and it may go


def test_days_needed_to_rule_a_run_out():
    # -0.12 and the smallest lift 0.03 are 0.15 apart: 28 * (0.22 / 0.15)^2 = 60.2
    assert decide(lift(-0.12, 0.22), 28, 0.03, 0.02).days_needed == 61


def test_between_harm_and_lift_more_days_must_rule_the_lift_out():
    d = decide(lift(0.01, 0.04), 28, 0.03, 0.02)                           # gap to 0.03 is 0.02
    assert (d.answer, d.days_needed) == ("wait", 112)


def test_a_result_on_the_line_does_not_ask_for_endless_days():
    assert decide(lift(0.03, 0.1), 28, 0.03, 0.02).days_needed == 112      # 0.05 above the harm line
    assert decide(lift(0.0299999, 0.1), 28, 0.03, 0.02).days_needed is None


def test_the_slot_goes_to_the_safest_lower_end_not_to_the_largest_guess():
    a, b = decide(lift(0.12, 0.13), 28, 0.03, 0.02), decide(lift(0.09, 0.04), 28, 0.03, 0.02)
    assert pick({"a": a, "b": b}) == "b"
    assert pick({"a": decide(lift(-0.2, 0.1), 28, 0.03, 0.02)}) is None


@pytest.mark.parametrize("harm", [0.0, 0.02])
def test_no_estimate_waits(harm):
    d = decide(None, 28, 0.03, harm)
    assert d.answer == "wait" and d.days_needed is None
