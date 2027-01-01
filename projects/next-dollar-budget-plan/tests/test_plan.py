import pytest

from nextdollar import plan
from nextdollar.stats import Estimate


def row(key, spend, avg, nxt, curve):
    return {"key": key, "name": key, "spend": spend, "avg": avg, "next": nxt, "curve": curve}


SLOW = [20, 45, 70, 95, 120, 145, 170, 195, 220, 245, 270, 295]
FAST = [80, 85, 90, 95, 100, 105, 110, 115, 120, 125, 130, 135]
ROWS = {
    "give": row("give", 60000, Estimate(0.006, 0.005, 0.007), Estimate(0.003, 0.002, 0.004), FAST),
    "take": row("take", 80000, Estimate(0.012, 0.011, 0.013), Estimate(0.007, 0.006, 0.008), SLOW),
    "untested": row("untested", 50000, None, None, FAST),
}


def test_the_receiver_uses_the_next_dollar_and_the_giver_the_average():
    m = plan.move(ROWS, "give", "take", 10000)
    assert m["year"]["point"] == pytest.approx(10000 * (0.007 * 295 - 0.006 * 135))
    assert m["year"]["low"] == pytest.approx(10000 * (0.006 * 295 - 0.007 * 135))
    assert m["year"]["high"] == pytest.approx(10000 * (0.008 * 295 - 0.005 * 135))


def test_a_move_can_win_over_the_year_and_cost_cash_now():
    m = plan.move(ROWS, "give", "take", 10000)
    assert m["year"]["point"] > 0 > m["cash_gap"]
    assert m["cash_gap"] == pytest.approx(10000 * (0.007 * 20 - 0.006 * 80))


def test_no_forecast_past_what_was_tested():
    m = plan.move(ROWS, "give", "take", 99999)
    assert m["dollars"] == m["limit"] == 40000
    assert "not tested above" in m["limit_reason"]


def test_no_forecast_for_a_row_without_a_test():
    with pytest.raises(plan.NoForecast):
        plan.move(ROWS, "give", "untested", 1000)
    with pytest.raises(plan.NoForecast):
        plan.move(ROWS, "give", "give", 1000)
