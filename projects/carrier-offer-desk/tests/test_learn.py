import math

import numpy as np
import pytest

from offerdesk.learn import BadLog, Lane, Learner, fit_lane, parse_log

LANE = Lane(rate=2000.0, spread=0.10, avail=(8.0, 2.0), priced=50)


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def test_log_lines_in_the_forms_people_paste():
    rows = parse_log("rate,outcome\n$2,050 yes\n1950, no\n2000\tno truck\n\n11/03, 2100, Yes\n")
    assert rows == [(2050, "yes"), (1950, "no"), (2000, "no truck"), (2100, "yes")]


@pytest.mark.parametrize("text,says", [
    ("2050 yes\nabc", "Line 2"), ("2050 maybe", "Line 1"), ("", "no rows"), ("99999999 yes", "Line 1")])
def test_a_bad_log_line_is_named(text, says):
    with pytest.raises(BadLog, match=says):
        parse_log(text)


def test_a_log_with_only_yeses_cannot_be_fitted():
    with pytest.raises(BadLog, match="refused"):
        fit_lane([(2000 + i, "yes") for i in range(20)])


def test_fit_finds_the_rate_half_the_carriers_accept():
    rng = np.random.default_rng(4)
    rows = [(r, "yes" if r >= f else "no") for r, f in
            zip(rng.uniform(1600, 2500, 400), 2000 * np.exp(rng.normal(0, 0.1, 400)), strict=True)]
    lane = fit_lane(rows + [(2000, "no truck")] * 100)
    assert lane.rate == pytest.approx(2000, rel=0.03) and lane.spread == pytest.approx(0.1, abs=0.03)
    assert lane.avail[0] / sum(lane.avail) == pytest.approx(0.8, abs=0.01)


def test_yes_moves_the_rate_down_and_no_moves_it_up():
    start = Learner(LANE)
    assert start.yes(2000).rate() < start.rate() < start.no(2000).rate()


def test_no_truck_is_not_evidence_about_the_rate():
    a, b = Learner(LANE), Learner(LANE).no_truck()
    assert b.rate() == a.rate() and b.ordinary() == a.ordinary()
    assert (a.avail(), b.avail()) == (0.8, pytest.approx(8 / 11))


def test_ordinary_day_odds_by_hand():
    # A no at 10 % over the usual rate. The rate itself varies by s around the lane, floors by 0.10 around that,
    # so P(no) = 1 - phi(ln 1.1 / sqrt(0.1^2 + s^2)), with s = 0.04 on an ordinary day and 0.20 on a broken one.
    def no(s):
        return 0.02 * 0.5 + 0.98 * (1 - phi(math.log(1.1) / math.hypot(0.10, s)))

    expect = 0.92 * no(0.04) / (0.92 * no(0.04) + 0.08 * no(0.20))
    assert Learner(LANE).no(2200).ordinary() == pytest.approx(expect, abs=0.003)


def test_a_high_ask_by_hand_and_a_second_one_breaks_trust():
    # An ask of 2,700 puts the lowest rate between 2,700/1.10 and 2,700.
    def between(s):
        w = math.hypot(0.10, s)
        return 0.02 * 0.05 + 0.98 * (phi(math.log(1.35) / w) - phi(math.log(1.35 / 1.10) / w))

    expect = 0.92 * between(0.04) / (0.92 * between(0.04) + 0.08 * between(0.20))
    one = Learner(LANE).ask(2700, 2000)
    assert one.ordinary() == pytest.approx(expect, abs=0.003) and 0.7 < expect < 0.85
    assert one.ask(2650, 2100).ordinary() < 0.5 and one.ask(2650, 2100).rate() > one.rate() + 50


def test_cheap_yeses_also_break_trust():
    cheap = Learner(LANE)
    for r in (1600, 1550, 1500):
        cheap = cheap.yes(r)
    assert cheap.ordinary() < 0.35 and cheap.rate() < 1750


def test_one_absurd_ask_cannot_run_away_with_the_rate():
    assert Learner(LANE).ask(9000, 2000).rate() < 2300


def test_order_of_replies_does_not_matter():
    a = Learner(LANE).no(2000).ask(2400, 2100)
    b = Learner(LANE).ask(2400, 2100).no(2000)
    assert a.rate() == pytest.approx(b.rate()) and a.ordinary() == pytest.approx(b.ordinary())
